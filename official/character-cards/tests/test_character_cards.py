"""Character cards: PNG and JSON cards, V1-V3, as characters with notes (case C31)."""

import base64
import importlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
plugin = importlib.import_module("character_cards")
cards = importlib.import_module("character_cards.cards")

V2 = {
    "spec": "chara_card_v2",
    "spec_version": "2.0",
    "data": {
        "name": "Seraphina",
        "description": "{{char}} is a forest guardian. She heals travellers.",
        "personality": "kind, protective",
        "scenario": "{{user}} wakes up in her glade.",
        "first_mes": '*Seraphina smiles softly.* "You are safe now, {{user}}."',
        "mes_example": "<START>\n{{char}}: Rest, traveller.",
        "system_prompt": "",
        "tags": ["fantasy"],
        "character_book": {
            "entries": [
                {
                    "keys": ["Eldoria"],
                    "content": "Eldoria is the forest {{char}} protects.",
                    "enabled": True,
                },
                {"keys": ["secret"], "content": "Hidden.", "enabled": False},
                {"keys": [], "content": "No keys."},
            ]
        },
    },
}


def png_with(chunks: dict[str, bytes]) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    body = b"\x89PNG\r\n\x1a\n" + chunk(
        b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    )
    for key, value in chunks.items():
        body += chunk(b"tEXt", key.encode("latin-1") + b"\0" + value)
    return body + chunk(b"IDAT", zlib.compress(b"\0\0\0\0\0")) + chunk(b"IEND", b"")


def b64(data: dict) -> bytes:
    return base64.b64encode(json.dumps(data).encode("utf-8"))


def test_reads_v2_from_a_png_and_v3_wins_over_it():
    card = cards.parse(png_with({"chara": b64(V2)}))
    assert (card.name, card.spec, card.lore) == (
        "Seraphina",
        "v2",
        [(["Eldoria"], "Eldoria is the forest {{char}} protects.")],
    )
    v3 = {
        **V2,
        "spec": "chara_card_v3",
        "data": {**V2["data"], "name": "Seraphina V3", "nickname": "Sera"},
    }
    both = cards.parse(png_with({"chara": b64(V2), "ccv3": b64(v3)}))
    assert (both.name, both.spec, both.nickname) == ("Seraphina V3", "v3", "Sera")


def test_reads_json_cards_v1_and_v2():
    v1 = cards.parse(
        json.dumps(
            {"name": "Bob", "description": "He fixes cars.", "first_mes": "Hi."}
        ).encode()
    )
    assert (v1.name, v1.spec, v1.first_mes) == ("Bob", "v1", "Hi.")
    assert cards.parse(json.dumps(V2).encode("utf-8-sig")).name == "Seraphina"


@pytest.mark.parametrize(
    "blob",
    [
        b"\x89PNG\r\n\x1a\n" + b"junk",
        png_with({"comment": b"hello"}),
        b"not json",
        b"[1, 2]",
        json.dumps({"description": "x"}).encode(),
    ],
)
def test_refuses_what_is_not_a_card(blob):
    with pytest.raises(cards.CardError):
        cards.parse(blob)


def test_turns_a_card_into_her_character():
    card = cards.parse(json.dumps(V2).encode())
    text = cards.instruction(card)
    assert text.startswith("Ты — Seraphina.")
    assert "Seraphina is a forest guardian" in text and "{{" not in text
    assert "собеседник wakes up" in text
    assert "Без эмодзи" in text
    # Role-play actions in asterisks are not said aloud.
    assert cards.greeting(card) == '"You are safe now."'
    assert cards.gender(card) == "female"
    assert (
        cards.gender(
            cards.parse(
                json.dumps(
                    {"name": "Bob", "description": "He is tall, his car is red."}
                ).encode()
            )
        )
        == "male"
    )
    assert cards.character_id(card) == "seraphina"
    assert cards.character_id(cards.Card(name="Серафина")).startswith("card-")
    assert cards.aliases(cards.Card(name="Seraphina Moon", nickname="Sera")) == [
        "Seraphina Moon",
        "Sera",
        "Seraphina",
    ]


class FakeCore:
    def __init__(self):
        self.characters: dict[str, dict] = {}
        self.notes: dict[int, tuple[str, list[str]]] = {}

    def add(self, cid, **fields):
        self.characters[cid] = {
            "id": cid,
            "name": fields["name"],
            "plugin": "character-cards",
            "source": fields["source"],
            **fields,
        }
        return {k: self.characters[cid][k] for k in ("id", "name", "plugin", "source")}

    def remove(self, cid):
        return self.characters.pop(cid, None) is not None

    def list(self):
        return [
            {k: c[k] for k in ("id", "name", "plugin", "source")}
            for c in self.characters.values()
        ]


class FakeNotes:
    def __init__(self, core):
        self.core = core

    def add(self, text, keywords):
        if not keywords:
            raise ValueError("a plugin's note needs a keyword")
        note = len(self.core.notes) + 100
        self.core.notes[note] = (text, keywords)
        return note

    def remove(self, note):
        return self.core.notes.pop(note, None) is not None


def _setup(tmp_path, monkeypatch):
    from aiko.sdk import Characters, KeywordNotes, PluginContext

    monkeypatch.setenv("AIKO_HOME", str(tmp_path / "home"))
    core = FakeCore()

    class Services:
        def characters(self, plugin_id):
            return Characters(core)

        def notes(self, plugin_id):
            return KeywordNotes(FakeNotes(core))

    ctx = PluginContext(
        plugin_id="character-cards",
        config=plugin.Config(),
        permissions={"characters": ["add"], "memory": ["notes"]},
    )
    ctx._services = Services()
    plugin.register(ctx)
    return ctx, core


def test_page_imports_from_the_folder_and_by_upload_and_removes(tmp_path, monkeypatch):
    ctx, core = _setup(tmp_path, monkeypatch)
    assert set(ctx.apps) == {"cards"}
    (plugin.folder() / "seraphina.png").write_bytes(png_with({"chara": b64(V2)}))
    (plugin.folder() / "broken.json").write_text("{", encoding="utf-8")

    listed = plugin.handle({"action": "list"})
    assert [f.get("name") for f in listed["files"]] == [None, "Seraphina"]
    assert "problem" in listed["files"][0]

    answer = plugin.handle(
        {"action": "import", "file": "seraphina.png", "agreed": True}
    )
    assert answer["added"]["id"] == "seraphina" and answer["added"]["notes"] == 1
    added = core.characters["seraphina"]
    assert (
        added["instruction"].startswith("Ты — Seraphina.")
        and added["gender"] == "female"
    )
    assert list(core.notes.values()) == [
        ("Eldoria is the forest Seraphina protects.", ["Eldoria"])
    ]
    assert answer["files"][1]["imported"] is True

    # Importing again replaces its notes instead of piling them up.
    plugin.handle({"action": "import", "file": "seraphina.png", "agreed": True})
    assert len(core.notes) == 1

    bob = base64.b64encode(
        json.dumps({"name": "Bob", "description": "He is a mechanic."}).encode()
    ).decode()
    uploaded = plugin.handle(
        {"action": "upload", "name": "../../bob.json", "data": bob, "agreed": True}
    )
    assert uploaded["added"]["id"] == "bob" and (plugin.folder() / "bob.json").exists()
    assert not (tmp_path / "bob.json").exists()

    refused = plugin.handle(
        {
            "action": "upload",
            "agreed": True,
            "name": "x.png",
            "data": base64.b64encode(b"nope").decode(),
        }
    )
    assert "error" in refused and not (plugin.folder() / "x.png").exists()
    assert "error" in plugin.handle(
        {"action": "import", "file": "../etc/passwd", "agreed": True}
    )

    plugin.handle({"action": "remove", "id": "seraphina"})
    assert "seraphina" not in core.characters and core.notes == {}


def test_import_and_upload_need_the_18_plus_agreement(tmp_path, monkeypatch):
    _ctx, core = _setup(tmp_path, monkeypatch)
    (plugin.folder() / "seraphina.png").write_bytes(png_with({"chara": b64(V2)}))
    bob = base64.b64encode(json.dumps({"name": "Bob"}).encode()).decode()

    for request in (
        {"action": "import", "file": "seraphina.png"},
        {"action": "import", "file": "seraphina.png", "agreed": "yes"},
        {"action": "upload", "name": "bob.json", "data": bob},
    ):
        answer = plugin.handle(request)
        assert "error" in answer and "added" not in answer
    assert core.characters == {} and core.notes == {}
    assert not (plugin.folder() / "bob.json").exists()


def test_the_page_has_words_of_its_own_for_every_reason(tmp_path, monkeypatch):
    """CC3: a wrong file was explained in English in every language."""
    _setup(tmp_path, monkeypatch)
    signs = [
        re.compile(sign.replace("\\+", "[+]"))
        for sign in re.findall(r"\[/(.+?)/, '\w+'\]", plugin.PAGE)
    ]
    assert len(signs) == 5
    empty_png = b"\x89PNG\r\n\x1a\n"
    reasons = [
        plugin.handle({"action": "import"})["error"],
        plugin.handle({"action": "import", "file": "x", "agreed": True})["error"],
    ]
    for blob in (b"nope", b"[]", b"{}", empty_png, b" " * (cards.MAX_FILE + 1)):
        with pytest.raises(cards.CardError) as refused:
            cards.parse(blob)
        reasons.append(str(refused.value))
    for reason in reasons:
        assert any(sign.search(reason) for sign in signs), reason
    for lang in ("en", "uk", "ru", "es", "ja"):
        assert f"    {lang}: {{ h:" in plugin.PAGE


def test_a_packed_card_unpacks_no_further_than_a_card_may_be():
    assert (
        len(cards._inflate(zlib.compress(b"0" * (cards.MAX_FILE + 999))))
        == cards.MAX_FILE
    )
