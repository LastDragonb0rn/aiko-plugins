"""Books she reads aloud: EPUB, FB2 and TXT from a folder (roadmap E20 step 2).

Core does the reading (SDK 1.11 `read_aloud`): pieces in her voice between
her replies, a pause when anyone talks, the place kept per key. The key here
is the book AND the listener (`speaker(params)`), so two people reading the
same book each keep their own bookmark.

No spoilers: asked what happened so far, her tool gets only the chapters
and the text up to that listener's bookmark, never a word after it.

The story so far (SDK 1.17 jobs + 1.18 `ctx.think`, on a Core that has
them): every half hour a heavy job, which waits while anyone is talking,
sums up what each listener has heard since the last summary, so a question
about a long book gets the whole plot, not only its last pages.
"""

from __future__ import annotations

import asyncio
import difflib
import json
from pathlib import Path

from aiko.sdk import PluginConfig, PluginContext, gendered, live, place, read_aloud, speaker
from pipecat.services.llm_service import FunctionCallParams
from pydantic import Field

from . import library

# What she is given to recall the story so far: the last of the text heard.
RECALL_CHARS = 6000
# Within this many characters of the end a book counts as finished.
NEAR_END = 300

NO_SPOILERS = (
    "Tell only what happened up to here. Never say or hint at anything after "
    "this point, even if you know the book: the listener has not heard it yet."
)

# The story so far is brought up to date when this much more was heard.
SUMMARY_STEP = 4000
# The most new text one summary request takes; a longer gap takes more runs.
SUMMARY_CHUNK = 20000
# Summary requests in one run of the job (each is one brain call).
SUMMARY_CALLS = 3
# How often the job looks for new listening.
SUMMARY_EVERY_S = 1800

# Developer text for her brain (never spoken): fold new text into the summary.
SUMMARY_REQUEST = (
    "Keep a running summary of a book someone is listening to. Below is the "
    "summary so far (may be empty) and the next part they heard. Write the "
    "updated summary: the plot, the main characters and what they did, in at "
    "most 250 words, in the book's language. Use only these texts; never add "
    "anything from later in the book, even if you know it.\n\n"
    "Book: {title}\n\nSummary so far:\n{summary}\n\nNext part heard:\n{part}"
)

_ctx: PluginContext | None = None


class Config(PluginConfig):
    """Settings, filled from `plugins.books` in the profile."""

    # The folder with the books on Core's computer. Empty: the plugin's own
    # `library` folder in its data folder.
    folder: str = live(Field(""))


def _folder() -> Path:
    ctx = _ctx
    assert ctx is not None, "register() first"
    chosen = str(getattr(ctx.config, "folder", "") or "").strip()
    folder = Path(chosen).expanduser() if chosen else ctx.data_dir / "library"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _cache() -> Path:
    assert _ctx is not None
    return _ctx.data_dir / "cache"


def _books() -> list[library.Book]:
    found = []
    for path in library.files(_folder()):
        try:
            found.append(library.load(path, _cache()))
        except Exception as e:  # noqa: BLE001 - one broken file must not hide the rest
            if _ctx is not None:
                _ctx.log.warning(f"Books: cannot read {path.name}: {e!r}")
    return found


def find(books: list[library.Book], title: str) -> library.Book | None:
    """The book whose title (or author) is closest to what was said."""
    if not books:
        return None
    if not title.strip():
        return None
    said = title.lower().strip()
    for book in books:
        if said in book.title.lower() or (book.author and said in book.author.lower()):
            return book
    names = {book.title.lower(): book for book in books}
    match = difflib.get_close_matches(said, list(names), n=1, cutoff=0.4)
    return names[match[0]] if match else None


def listener_of(params) -> str:
    found = speaker(params)
    return found.key if found and found.key else "owner"


def key(book: library.Book, listener: str) -> str:
    return f"books:{book.id}:{listener}"


def progress(book: library.Book, listener: str) -> dict:
    position = place(key(book, listener))
    return {
        "title": book.title,
        "author": book.author,
        "percent": round(100 * position / max(1, len(book.text))),
        "chapter": library.chapter_at(book, position),
    }


def finished(book: library.Book, position: int) -> bool:
    """Read to the end (the last few lines left count as the end)."""
    return position >= len(book.text) - min(NEAR_END, len(book.text) // 10)


def last_read(books: list[library.Book], listener: str) -> library.Book | None:
    started = [
        b for b in books if 0 < place(key(b, listener)) and not finished(b, place(key(b, listener)))
    ]
    return started[0] if started else None


def _state_file(name: str) -> Path:
    assert _ctx is not None
    return _ctx.data_dir / name


def _read_json(name: str) -> dict:
    try:
        data = json.loads(_state_file(name).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(name: str, data: dict) -> None:
    path = _state_file(name)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _remember_listener(book: library.Book, listener: str) -> None:
    listening = _read_json("listening.json")
    if listening.get(key(book, listener)) != book.id:
        listening[key(book, listener)] = book.id
        _write_json("listening.json", listening)


def summary_of(book: library.Book, listener: str, position: int) -> tuple[str, int]:
    """The summary kept for this listener and how far it reaches (never past `position`)."""
    kept = _read_json("summaries.json").get(key(book, listener)) or {}
    upto = int(kept.get("upto", 0))
    if upto <= 0 or upto > position:
        return "", 0  # none yet, or they went back: an older summary would spoil
    return str(kept.get("text", "")), upto


def story_so_far(book: library.Book, listener: str) -> dict:
    position = place(key(book, listener))
    heard = book.text[:position]
    found = {
        "title": book.title,
        "chapters_heard": [t for o, t in book.chapters if o < position],
        "last_heard": heard[-RECALL_CHARS:],
        "percent": round(100 * position / max(1, len(book.text))),
        "rule": NO_SPOILERS,
    }
    summary, _ = summary_of(book, listener, position)
    if summary:
        found["summary"] = summary
    return found


async def catch_up(data: dict) -> str:
    """The job: bring each listener's story so far up to their bookmark."""
    assert _ctx is not None
    books_by_id = {b.id: b for b in await asyncio.to_thread(_books)}
    listening = _read_json("listening.json")
    calls, updated = 0, []
    for book_key, book_id in listening.items():
        book = books_by_id.get(book_id)
        if book is None:
            continue
        listener = book_key.split(":", 2)[2]
        position = place(book_key)
        summary, upto = summary_of(book, listener, position)
        while position - upto >= SUMMARY_STEP and calls < SUMMARY_CALLS:
            part = book.text[upto : min(position, upto + SUMMARY_CHUNK)]
            summary = await _ctx.think(
                SUMMARY_REQUEST.format(title=book.title, summary=summary or "-", part=part)
            )
            calls += 1
            upto += len(part)
            summaries = _read_json("summaries.json")
            summaries[book_key] = {"upto": upto, "text": summary}
            _write_json("summaries.json", summaries)
            updated.append(book.title)
    return f"summed up {', '.join(dict.fromkeys(updated))}" if updated else "nothing new heard"


async def books_list(params: FunctionCallParams):
    """The books in her library, with how far the person talking has listened."""
    books = await asyncio.to_thread(_books)
    listener = listener_of(params)
    await params.result_callback(
        {"books": [progress(b, listener) for b in books], "folder": str(_folder())}
        if books
        else {"books": [], "note": "the library is empty: put EPUB, FB2 or TXT files in the folder", "folder": str(_folder())}
    )


async def books_read(params: FunctionCallParams, title: str = ""):
    """Read a book aloud, from where the person talking stopped last time.

    Use it for "почитай книгу ...", and with no title for "давай дальше
    книгу" (the book they were listening to). Say a few words, then the
    reading starts; it pauses when anyone talks and continue_reading goes on.

    Args:
        title: The book's title or author as they said it; empty for the one
            they were listening to.
    """
    books = await asyncio.to_thread(_books)
    listener = listener_of(params)
    book = find(books, title) if title else last_read(books, listener)
    if book is None:
        await params.result_callback(
            {"found": False, "books": [b.title for b in books][:20]}
        )
        return
    start = place(key(book, listener))
    if finished(book, start):
        start = 0
    await asyncio.to_thread(_remember_listener, book, listener)
    await params.result_callback(
        read_aloud(
            book.text,
            key=key(book, listener),
            start=start,
            title=book.title,
            chapter=library.chapter_at(book, start),
            percent=round(100 * start / max(1, len(book.text))),
        )
    )


async def books_story_so_far(params: FunctionCallParams, title: str = ""):
    """What the person talking has heard of a book so far, to recall the plot.

    Use it when they ask what happened, who someone is, or where you stopped.
    It gives only the part they have heard: never tell anything after it.

    Args:
        title: The book; empty for the one they were listening to.
    """
    books = await asyncio.to_thread(_books)
    listener = listener_of(params)
    book = find(books, title) if title else last_read(books, listener)
    if book is None:
        await params.result_callback({"found": False})
        return
    await params.result_callback(story_so_far(book, listener))


# The library page's words about the character, in each language, with
# `{female|male}` choices Core resolves for the active one (SDK 1.15; aisuka
# M201: Jarvis was «её»). `{book}` is filled in by the page.
PAGE_WORDS = {
    "en": {
        "ask": 'Ask {her|him}: "read me {book}".',
        "folder": "Books are EPUB, FB2 or TXT files in this folder on the computer Aiko Core runs on:",
    },
    "uk": {
        "ask": "Попросіть {її|його}: «почитай мені {book}».",
        "folder": "Книжки — це файли EPUB, FB2 чи TXT у цій теці на комп'ютері, де працює Aiko Core:",
    },
    "ru": {
        "ask": "Попросите {её|его}: «почитай мне {book}».",
        "folder": "Книги — это файлы EPUB, FB2 или TXT в этой папке на компьютере, где работает Aiko Core:",
    },
    "es": {
        "ask": "Pídale: «léeme {book}».",
        "folder": "Los libros son archivos EPUB, FB2 o TXT de esta carpeta en el ordenador donde funciona Aiko Core:",
    },
    "ja": {
        "ask": "{彼女|彼}に「{book}を読んで」と頼んでください。",
        "folder": "本は、Aiko Core が動いているコンピューターのこのフォルダーにある EPUB・FB2・TXT ファイルです：",
    },
}


async def library_call(request: dict) -> dict:
    """The library page: the books, the owner's progress in each, and its words."""
    books = await asyncio.to_thread(_books)
    words = {lang: {k: gendered(v) for k, v in texts.items()} for lang, texts in PAGE_WORDS.items()}
    return {"books": [progress(b, "owner") for b in books], "folder": str(_folder()), "words": words}


PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    for tool in (books_list, books_read, books_story_so_far):
        ctx.add_tool(tool)
    ctx.add_app(
        "library", {"en": "Books", "uk": "Книжки", "ru": "Книги", "es": "Libros", "ja": "本"}, PAGE, library_call
    )
    if hasattr(ctx, "add_job") and hasattr(ctx, "think"):
        # SDK 1.18 Core: the story so far is kept up to date in the background.
        ctx.add_job("catch_up", catch_up, every_s=SUMMARY_EVERY_S, heavy=True)
