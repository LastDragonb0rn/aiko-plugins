"""Books on disk as plain text with chapters: EPUB, FB2 and TXT, standard library only."""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

SUFFIXES = (".epub", ".fb2", ".txt")
# Paragraph break in the plain text.
BREAK = "\n\n"


@dataclass
class Book:
    id: str
    title: str
    author: str
    text: str
    # (offset, chapter title), in order.
    chapters: list[tuple[int, str]]


class _Text(HTMLParser):
    """XHTML to paragraphs; headings are noted as chapter titles."""

    BLOCKS = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "section", "tr"}
    SKIP = {"script", "style", "head", "title"}

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.heading = ""
        self._skip = 0
        self._in_heading = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        if tag in ("h1", "h2", "h3"):
            self._in_heading = True
        if tag in self.BLOCKS:
            self.parts.append(BREAK)

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)
        if tag in ("h1", "h2", "h3"):
            self._in_heading = False
        if tag in self.BLOCKS:
            self.parts.append(BREAK)

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_heading and not self.heading:
            self.heading = " ".join(data.split())
        self.parts.append(data)


def _clean(text: str) -> str:
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    return BREAK.join(p for p in paragraphs if p)


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _assemble(sections: list[tuple[str, str]]) -> tuple[str, list[tuple[int, str]]]:
    text, chapters = "", []
    for heading, body in sections:
        body = _clean(body)
        if not body:
            continue
        if text:
            text += BREAK
        if heading:
            chapters.append((len(text), heading))
        text += body
    return text, chapters


def read_txt(path: Path) -> tuple[str, str, str, list[tuple[int, str]]]:
    text = _clean(_decode(path.read_bytes()))
    chapters = [
        (m.start(), m.group(0).strip())
        for m in re.finditer(r"(?m)^(?:глава|розділ|chapter|часть|частина|part)\b[^\n]{0,60}$", text, re.I)
    ]
    return path.stem, "", text, chapters


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def read_fb2(path: Path) -> tuple[str, str, str, list[tuple[int, str]]]:
    root = ElementTree.fromstring(path.read_bytes())
    title, author = path.stem, ""
    for el in root.iter():
        name = _local(el.tag)
        if name == "book-title" and el.text:
            title = el.text.strip()
            break
    for el in root.iter():
        if _local(el.tag) == "author":
            names = [(c.text or "").strip() for c in el if _local(c.tag) in ("first-name", "last-name")]
            author = " ".join(n for n in names if n)
            break
    sections: list[tuple[str, str]] = []
    for body in (el for el in root if _local(el.tag) == "body"):
        if body.get("name") == "notes":
            continue
        for section in (el for el in body.iter() if _local(el.tag) == "section"):
            heading = ""
            paragraphs = []
            for child in section:
                name = _local(child.tag)
                if name == "title":
                    heading = " ".join("".join(child.itertext()).split())
                elif name in ("p", "poem", "cite", "epigraph", "subtitle"):
                    paragraphs.append("".join(child.itertext()))
            sections.append((heading, BREAK.join(paragraphs)))
    text, chapters = _assemble(sections)
    return title, author, text, chapters


def read_epub(path: Path) -> tuple[str, str, str, list[tuple[int, str]]]:
    with zipfile.ZipFile(path) as book:
        container = ElementTree.fromstring(book.read("META-INF/container.xml"))
        opf_path = next(el.get("full-path") for el in container.iter() if _local(el.tag) == "rootfile")
        opf = ElementTree.fromstring(book.read(opf_path))
        base = posixpath.dirname(opf_path)
        title, author = path.stem, ""
        for el in opf.iter():
            if _local(el.tag) == "title" and el.text and title == path.stem:
                title = el.text.strip()
            elif _local(el.tag) == "creator" and el.text and not author:
                author = el.text.strip()
        items = {el.get("id"): el.get("href") for el in opf.iter() if _local(el.tag) == "item"}
        spine = [el.get("idref") for el in opf.iter() if _local(el.tag) == "itemref"]
        sections = []
        for ref in spine:
            href = items.get(ref)
            if not href:
                continue
            name = posixpath.normpath(posixpath.join(base, href.split("#")[0]))
            try:
                page = _decode(book.read(name))
            except KeyError:
                continue
            parser = _Text()
            parser.feed(page)
            sections.append((parser.heading, "".join(parser.parts)))
    text, chapters = _assemble(sections)
    return title, author, text, chapters


READERS = {".epub": read_epub, ".fb2": read_fb2, ".txt": read_txt}


def book_id(path: Path) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", path.stem.lower()).strip("-")[:40]
    digest = hashlib.sha1(path.name.encode("utf-8")).hexdigest()[:6]
    return f"{slug or 'book'}-{digest}"


def load(path: Path, cache: Path) -> Book:
    """A book, parsed once and kept in `cache` until the file changes."""
    bid = book_id(path)
    stat = path.stat()
    stamp = f"{stat.st_size}:{int(stat.st_mtime)}"
    kept = cache / f"{bid}.json"
    try:
        data = json.loads(kept.read_text(encoding="utf-8"))
        if data.get("stamp") == stamp:
            return Book(bid, data["title"], data["author"], data["text"], [tuple(c) for c in data["chapters"]])
    except (OSError, ValueError, KeyError):
        pass
    title, author, text, chapters = READERS[path.suffix.lower()](path)
    cache.mkdir(parents=True, exist_ok=True)
    kept.write_text(
        json.dumps({"stamp": stamp, "title": title, "author": author, "text": text, "chapters": chapters}, ensure_ascii=False),
        encoding="utf-8",
    )
    return Book(bid, title, author, text, list(chapters))


def files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in SUFFIXES)


def chapter_at(book: Book, position: int) -> str:
    found = ""
    for offset, title in book.chapters:
        if offset > position:
            break
        found = title
    return found
