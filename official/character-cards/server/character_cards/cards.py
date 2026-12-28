"""Reading SillyTavern character cards: PNG with the card inside, or JSON.

A card is JSON: V1 is flat (`name`, `description`, `first_mes`, ...); V2
(`spec: chara_card_v2`) and V3 (`chara_card_v3`) keep the same fields under
`data`, plus a lorebook (`character_book`). In a PNG the JSON is base64 in a
text chunk: `ccv3` for V3, `chara` for older cards (both may be present; V3
wins).

Only the standard library: cards come from anywhere, so nothing here runs
what it reads; sizes are capped.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import struct
import zlib
from dataclasses import dataclass, field

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_FILE = 20 * 1024 * 1024
MAX_FIELD = 6000
MAX_ENTRIES = 60


class CardError(ValueError):
    """Not a character card, or a broken one; the message says why."""


@dataclass
class Card:
    name: str
    description: str = ""
    personality: str = ""
    scenario: str = ""
    first_mes: str = ""
    system_prompt: str = ""
    mes_example: str = ""
    nickname: str = ""
    creator: str = ""
    tags: list[str] = field(default_factory=list)
    # The lorebook: (keys, content) of each enabled entry.
    lore: list[tuple[list[str], str]] = field(default_factory=list)
    spec: str = "v1"


def _inflate(data: bytes) -> bytes:
    """Unpacked text, no more of it than a card may hold: a small file can unpack to gigabytes."""
    return zlib.decompressobj().decompress(data, MAX_FILE)


def _png_chunks(blob: bytes) -> dict[str, bytes]:
    """The text chunks of a PNG, by keyword (tEXt, zTXt and iTXt)."""
    if not blob.startswith(PNG_SIGNATURE):
        raise CardError("not a PNG file")
    found: dict[str, bytes] = {}
    at = len(PNG_SIGNATURE)
    while at + 8 <= len(blob):
        (length,) = struct.unpack(">I", blob[at : at + 4])
        kind = blob[at + 4 : at + 8]
        data = blob[at + 8 : at + 8 + length]
        at += 12 + length
        if kind == b"tEXt" and b"\0" in data:
            key, value = data.split(b"\0", 1)
            found[key.decode("latin-1").lower()] = value
        elif kind == b"zTXt" and b"\0" in data:
            key, rest = data.split(b"\0", 1)
            try:
                found[key.decode("latin-1").lower()] = _inflate(rest[1:])
            except zlib.error:
                continue
        elif kind == b"iTXt" and b"\0" in data:
            key, rest = data.split(b"\0", 1)
            compressed = rest[:1] == b"\x01"
            parts = rest[2:].split(b"\0", 2)
            if len(parts) == 3:
                text = parts[2]
                try:
                    found[key.decode("latin-1").lower()] = (
                        _inflate(text) if compressed else text
                    )
                except zlib.error:
                    continue
        elif kind == b"IEND":
            break
    return found


def _json_from_png(blob: bytes) -> dict:
    chunks = _png_chunks(blob)
    for key in ("ccv3", "chara"):
        if key in chunks:
            raw = chunks[key].strip()
            try:
                text = base64.b64decode(raw, validate=False).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                text = raw.decode("utf-8", errors="replace")
            try:
                data = json.loads(text)
            except json.JSONDecodeError as e:
                raise CardError(f"the card inside the PNG is not JSON: {e}") from e
            if isinstance(data, dict):
                return data
    raise CardError("this PNG has no character card inside (no 'chara' or 'ccv3' text)")


def _text(value: object) -> str:
    return (
        str(value).strip()[:MAX_FIELD] if isinstance(value, (str, int, float)) else ""
    )


def parse(blob: bytes) -> Card:
    """A card from a PNG's or a JSON file's bytes."""
    if len(blob) > MAX_FILE:
        raise CardError("the file is too big for a character card")
    if blob.startswith(PNG_SIGNATURE):
        raw = _json_from_png(blob)
    else:
        try:
            raw = json.loads(blob.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise CardError(f"not a PNG card and not JSON: {e}") from e
        if not isinstance(raw, dict):
            raise CardError("a card is a JSON object")
    spec = str(raw.get("spec") or "")
    data = raw.get("data") if isinstance(raw.get("data"), dict) else raw
    name = " ".join(_text(data.get("name")).split())[:80]
    if not name:
        raise CardError("the card has no name")
    lore: list[tuple[list[str], str]] = []
    book = data.get("character_book")
    if isinstance(book, dict) and isinstance(book.get("entries"), list):
        for entry in book["entries"]:
            if not isinstance(entry, dict) or entry.get("enabled") is False:
                continue
            keys = [
                k.strip()
                for k in entry.get("keys") or []
                if isinstance(k, str) and k.strip()
            ]
            content = _text(entry.get("content"))
            if keys and content:
                lore.append((keys[:8], content[:1500]))
            if len(lore) >= MAX_ENTRIES:
                break
    tags = data.get("tags") if isinstance(data.get("tags"), list) else []
    return Card(
        name=name,
        description=_text(data.get("description")),
        personality=_text(data.get("personality")),
        scenario=_text(data.get("scenario")),
        first_mes=_text(data.get("first_mes")),
        system_prompt=_text(data.get("system_prompt")),
        mes_example=_text(data.get("mes_example")),
        nickname=_text(data.get("nickname")),
        creator=_text(data.get("creator")),
        tags=[str(t) for t in tags if isinstance(t, str)][:20],
        lore=lore,
        spec="v3" if "v3" in spec else "v2" if "v2" in spec else "v1",
    )


# ---- turning a card into her character ----------------------------------------

# The person's name is not known to the card; this stands in for {{user}}.
# Character data: it ends up in what she reads as her own instruction.
USER_WORD = "собеседник"

_MACROS = [
    (re.compile(r"\{\{\s*char\s*\}\}|<BOT>", re.IGNORECASE), "char"),
    (re.compile(r"\{\{\s*user\s*\}\}|<USER>", re.IGNORECASE), "user"),
]
_OTHER_MACRO = re.compile(r"\{\{[^{}]*\}\}")


def fill(text: str, name: str, user: str = USER_WORD) -> str:
    """The card's text with {{char}} and {{user}} put in, other macros dropped."""
    for pattern, which in _MACROS:
        text = pattern.sub(name if which == "char" else user, text)
    text = _OTHER_MACRO.sub("", text)
    # A name left out ("Hi, {{user}}!" said to whoever is there) leaves no stray comma.
    text = re.sub(r"[ \t]*,[ \t]*(?=[.!?…,])", "", text)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


_ACTION = re.compile(r"\*[^*\n]{1,400}\*")


def spoken(text: str) -> str:
    """A line to say aloud: role-play actions in *asterisks* and markup out."""
    text = _ACTION.sub(" ", text)
    text = re.sub(r"[_#>`~]", "", text)
    text = re.sub(r"\s*\n\s*", " ", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def gender(card: Card) -> str:
    """female or male, by the pronouns the card uses for its character; female if unclear."""
    words = re.findall(r"[a-zа-яё]+", f"{card.description} {card.personality}".lower())
    male = sum(w in {"he", "him", "his", "himself", "он", "его", "ему"} for w in words)
    female = sum(
        w in {"she", "her", "hers", "herself", "она", "её", "ее", "ей"} for w in words
    )
    return "male" if male > female else "female"


def character_id(card: Card) -> str:
    """The character's id: its name in Latin letters, else a short hash of it."""
    word = re.sub(r"[^a-z0-9]+", "-", card.name.lower()).strip("-")[:40]
    if not word:
        word = "card-" + hashlib.sha1(card.name.encode("utf-8")).hexdigest()[:8]
    return word


def instruction(card: Card) -> str:
    """Her system instruction for this character (character data, so Russian)."""
    name = card.name
    parts = [
        f"Ты — {name}. Ты говоришь от лица этого персонажа, от первого лица, и не выходишь из роли."
    ]
    if card.description:
        parts.append(fill(card.description, name))
    if card.personality:
        parts.append("Характер: " + fill(card.personality, name))
    if card.scenario:
        parts.append("Обстановка: " + fill(card.scenario, name))
    if card.system_prompt:
        parts.append(fill(card.system_prompt, name))
    if card.mes_example:
        parts.append(
            "Примеры того, как ты говоришь (только для стиля, не повторяй их):\n"
            + fill(card.mes_example, name)[:1500]
        )
    parts.append(
        "Как ты отвечаешь:\n"
        "- Твои ответы звучат вслух, как в живом голосовом чате: обычно одна-две "
        "короткие фразы, длинно только если попросили.\n"
        "- Без эмодзи, списков, действий в звёздочках и другой разметки.\n"
        "- Отвечай на языке собеседника."
    )
    return "\n\n".join(p for p in parts if p.strip())


def greeting(card: Card) -> str:
    """Her first line: the card's first message, said to whoever is there (no {{user}} name)."""
    return spoken(fill(card.first_mes, card.name, user=""))[:1000]


def aliases(card: Card) -> list[str]:
    names = [card.name]
    if card.nickname and card.nickname != card.name:
        names.append(card.nickname)
    first = card.name.split()[0]
    if first not in names:
        names.append(first)
    return names
