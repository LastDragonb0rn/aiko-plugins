"""The Books plugin: EPUB/FB2/TXT, a bookmark per listener, no spoilers (case C29)."""

import asyncio
import importlib
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
books = importlib.import_module("books")
library = importlib.import_module("books.library")

FB2 = """<?xml version="1.0" encoding="utf-8"?>
<FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0">
<description><title-info><author><first-name>Антон</first-name><last-name>Чехов</last-name></author>
<book-title>Каштанка</book-title></title-info></description>
<body>
<section><title><p>Глава первая</p></title><p>Молодая рыжая собака потерялась.</p><p>Она искала хозяина.</p></section>
<section><title><p>Глава вторая</p></title><p>Незнакомец взял её к себе.</p></section>
<section><title><p>Глава седьмая</p></title><p>В цирке она узнала хозяина и убежала к нему.</p></section>
</body>
<body name="notes"><section><p>Примечание.</p></section></body>
</FictionBook>"""


def _epub(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="OEBPS/c.opf"/></rootfiles></container>')
        z.writestr(
            "OEBPS/c.opf",
            '<package xmlns:dc="http://purl.org/dc/elements/1.1/"><metadata><dc:title>Sea Story</dc:title>'
            "<dc:creator>Jane Roe</dc:creator></metadata>"
            '<manifest><item id="a" href="a.xhtml"/><item id="b" href="text/b.xhtml"/></manifest>'
            '<spine><itemref idref="a"/><itemref idref="b"/></spine></package>',
        )
        z.writestr("OEBPS/a.xhtml", "<html><head><style>p{}</style></head><body><h1>One</h1><p>The ship left.</p></body></html>")
        z.writestr("OEBPS/text/b.xhtml", "<html><body><h1>Two</h1><p>A storm came.</p><p>They were saved.</p></body></html>")


def test_reads_the_three_formats(tmp_path):
    (tmp_path / "k.fb2").write_text(FB2, encoding="utf-8")
    _epub(tmp_path / "s.epub")
    (tmp_path / "t.txt").write_bytes("Глава 1\n\nЖил-был кот.\n\nГлава 2\n\nКот ушёл.".encode("cp1251"))
    fb2 = library.load(tmp_path / "k.fb2", tmp_path / "cache")
    assert (fb2.title, fb2.author) == ("Каштанка", "Антон Чехов")
    assert [t for _, t in fb2.chapters] == ["Глава первая", "Глава вторая", "Глава седьмая"]
    assert "Примечание" not in fb2.text
    epub = library.load(tmp_path / "s.epub", tmp_path / "cache")
    assert (epub.title, epub.author) == ("Sea Story", "Jane Roe")
    assert [t for _, t in epub.chapters] == ["One", "Two"] and "p{}" not in epub.text
    txt = library.load(tmp_path / "t.txt", tmp_path / "cache")
    assert "Жил-был кот." in txt.text and len(txt.chapters) == 2
    # Cached: the second load reads the cache.
    assert library.load(tmp_path / "k.fb2", tmp_path / "cache").text == fb2.text


def _setup(tmp_path, monkeypatch):
    from aiko.sdk import PluginContext

    monkeypatch.setenv("AIKO_HOME", str(tmp_path / "home"))
    folder = tmp_path / "shelf"
    folder.mkdir()
    (folder / "k.fb2").write_text(FB2, encoding="utf-8")
    ctx = PluginContext(plugin_id="books", config=books.Config(folder=str(folder)))
    books.register(ctx)
    return ctx


def _call(tool, who, **arguments):
    answers = []

    async def result_callback(result):
        answers.append(result)

    params = SimpleNamespace(result_callback=result_callback, speaker={"key": who, "name": "", "sure": True})
    asyncio.run(tool(params, **arguments))
    return answers[-1]


def test_each_listener_keeps_a_bookmark_and_hears_no_spoilers(tmp_path, monkeypatch):
    ctx = _setup(tmp_path, monkeypatch)
    assert set(ctx.apps) == {"library"} and len(ctx.tools) == 3
    first = _call(books.books_read, "speaker:1", title="каштанка")
    marker = first["read_aloud"]
    assert marker["start"] == 0 and marker["key"].endswith(":speaker:1") and first["chapter"] == "Глава первая"
    # Core read part of it to speaker 1 and kept the place.
    book = books._books()[0]
    middle = book.text.index("Незнакомец")
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    (home / "reading.json").write_text(json.dumps({marker["key"]: {"position": middle}}), encoding="utf-8")
    again = _call(books.books_read, "speaker:1")  # "go on with the book", no title
    assert again["read_aloud"]["start"] == middle and again["chapter"] == "Глава вторая"
    # Another listener starts from the beginning.
    assert _call(books.books_read, "speaker:2", title="Чехов")["read_aloud"]["start"] == 0
    story = _call(books.books_story_so_far, "speaker:1", title="Каштанка")
    assert "потерялась" in story["last_heard"]
    assert "цирке" not in json.dumps(story, ensure_ascii=False)  # the ending is never given
    assert story["chapters_heard"] == ["Глава первая"] and "Never" in story["rule"]


def test_library_lists_books_and_an_unknown_title_says_what_there_is(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    listed = _call(books.books_list, "speaker:1")
    assert listed["books"][0]["title"] == "Каштанка" and listed["books"][0]["percent"] == 0
    missing = _call(books.books_read, "speaker:1", title="Война и мир")
    assert missing == {"found": False, "books": ["Каштанка"]}
    page = asyncio.run(books.library_call({}))
    assert page["books"][0]["title"] == "Каштанка"
    assert "aiko.call" in books.PAGE


def test_the_story_so_far_is_summed_up_in_the_background_without_spoilers(tmp_path, monkeypatch):
    ctx = _setup(tmp_path, monkeypatch)
    assert "catch_up" in ctx.jobs and ctx.jobs["catch_up"].heavy
    monkeypatch.setattr(books, "SUMMARY_STEP", 10)
    monkeypatch.setattr(books, "SUMMARY_CHUNK", 40)
    asked = []

    async def think(request, *, as_her=False):
        asked.append(request)
        return f"summary {len(asked)}"

    monkeypatch.setattr(ctx, "think", think)
    assert asyncio.run(books.catch_up({})) == "nothing new heard"  # nobody listened yet
    marker = _call(books.books_read, "speaker:1", title="каштанка")["read_aloud"]
    book = books._books()[0]
    middle = book.text.index("Незнакомец")
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    (home / "reading.json").write_text(json.dumps({marker["key"]: {"position": middle}}), encoding="utf-8")

    assert asyncio.run(books.catch_up({})) == "summed up Каштанка"
    assert asked and all("цирке" not in r for r in asked)  # never past the bookmark
    assert len(asked) > 1 and "summary 1" in asked[1]  # each part builds on the last
    story = _call(books.books_story_so_far, "speaker:1", title="Каштанка")
    assert story["summary"] == f"summary {len(asked)}"
    # Another listener has no summary of their own.
    assert "summary" not in _call(books.books_story_so_far, "speaker:2", title="Каштанка")
    # Gone back to the start: the old summary would spoil, so none is given.
    (home / "reading.json").write_text(json.dumps({marker["key"]: {"position": 5}}), encoding="utf-8")
    assert "summary" not in _call(books.books_story_so_far, "speaker:1", title="Каштанка")


def test_the_library_page_speaks_of_the_active_character_and_never_hard_codes_her(tmp_path, monkeypatch):
    # aisuka cases M201/D119: for Jarvis the page said «Попросите её», «0% ·»,
    # and showed the PC's folder path on a phone.
    _setup(tmp_path, monkeypatch)
    import aiko.sdk.character as character

    monkeypatch.setattr(character, "character_gender", lambda: "male")
    page = asyncio.run(books.library_call({}))
    words = page["words"]
    assert "Попросите его" in words["ru"]["ask"] and "её" not in words["ru"]["ask"]
    assert "Попросіть його" in words["uk"]["ask"]
    assert words["en"]["ask"].startswith("Ask him")
    monkeypatch.setattr(character, "character_gender", lambda: "female")
    assert "Попросите её" in asyncio.run(books.library_call({}))["words"]["ru"]["ask"]
    # The page takes its words about the character from Core, never its own.
    assert "её" not in books.PAGE and "її" not in books.PAGE and "Ask her" not in books.PAGE
    # A book not started has no dangling separator; the folder is said to be on the computer.
    assert "{p}% · {c}" not in books.PAGE
    assert "folder" in page and words["ru"]["folder"]
    # On a phone or tablet the page shows no path from another computer.
    assert "Android|iPhone|iPad" in books.PAGE
