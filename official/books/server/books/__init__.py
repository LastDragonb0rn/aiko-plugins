"""Books she reads aloud: EPUB, FB2 and TXT from a folder (roadmap E20 step 2).

Core does the reading (SDK 1.11 `read_aloud`): pieces in her voice between
her replies, a pause when anyone talks, the place kept per key. The key here
is the book AND the listener (`speaker(params)`), so two people reading the
same book each keep their own bookmark.

No spoilers: asked what happened so far, her tool gets only the chapters
and the text up to that listener's bookmark, never a word after it.
"""

from __future__ import annotations

import asyncio
import difflib
from pathlib import Path

from aiko.sdk import PluginConfig, PluginContext, live, place, read_aloud, speaker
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


def story_so_far(book: library.Book, listener: str) -> dict:
    position = place(key(book, listener))
    heard = book.text[:position]
    return {
        "title": book.title,
        "chapters_heard": [t for o, t in book.chapters if o < position],
        "last_heard": heard[-RECALL_CHARS:],
        "percent": round(100 * position / max(1, len(book.text))),
        "rule": NO_SPOILERS,
    }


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


async def library_call(request: dict) -> dict:
    """The library page: the books and the owner's progress in each."""
    books = await asyncio.to_thread(_books)
    return {"books": [progress(b, "owner") for b in books], "folder": str(_folder())}


PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    for tool in (books_list, books_read, books_story_so_far):
        ctx.add_tool(tool)
    ctx.add_app("library", {"en": "Books", "uk": "Книжки", "ru": "Книги"}, PAGE, library_call)
