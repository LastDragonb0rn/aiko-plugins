"""Malikith arrives whole: who he is, his voice, his colour (case DL1)."""

import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
plugin = importlib.import_module("dark_lord")


class Shelf:
    def __init__(self):
        self.added = {}

    def add(self, character_id, **fields):
        self.added[character_id] = fields
        return {"id": character_id}


class Context:
    def __init__(self):
        self.characters = Shelf()


def him_as_added() -> dict:
    ctx = Context()
    plugin.register(ctx)
    assert list(ctx.characters.added) == ["mortimer"]
    return ctx.characters.added["mortimer"]


def test_he_is_a_whole_character():
    him = him_as_added()
    assert (him["name"], him["gender"]) == ("Malikith", "male")
    assert him["instruction"].startswith("Ты — Маликит")
    assert him["greeting"] and him["voice"] and him["orb"]
    assert {"Маликит", "Маликіт"} <= set(him["aliases"])


def test_he_is_bundled_so_the_persons_changes_stay():
    assert him_as_added()["bundled"] is True


def test_his_instruction_keeps_the_rules_every_character_needs():
    text = " ".join(him_as_added()["instruction"].split())
    assert "озвучены вслух" in text  # no emoji, no lists: it is spoken
    assert "на том языке, на котором" in text
    assert "плохо, страшно" in text  # the act stops when somebody is unwell
    assert len(text) < 12_000  # Core cuts a longer one


def test_core_makes_a_persona_of_him():
    """Only in a Core checkout: the persona loads with his voice and colour."""
    import pytest

    imported = pytest.importorskip("companion.persona.imported")
    from companion.persona import load_persona
    from companion.prefs import get_preferences

    added = imported.add_character(get_preferences(), "dark-lord", "mortimer", **him_as_added())
    assert added is not None
    persona = load_persona("mortimer")
    assert (persona.name, persona.voice, persona.orb_color) == ("Malikith", "eng_m4", "#e0486e")
    assert "несостоявшийся повелитель" in persona.system_instruction
    assert "{" not in persona.system_instruction
    assert persona.is_addressed_in("Маликит, что с погодой?")
    assert "mortimer" in get_preferences().profiles()


def test_he_hears_his_name_as_speech_recognition_writes_it():
    """GigaAM on spoken lines, 2027-01-01: most came out in Latin letters (case DL7)."""
    import pytest

    imported = pytest.importorskip("companion.persona.imported")
    from companion.persona import load_persona
    from companion.prefs import get_preferences

    imported.add_character(get_preferences(), "dark-lord", "mortimer", **him_as_added())
    persona = load_persona("mortimer")
    for heard in (
        "Malikit который час?",
        "Malekit который час?",
        "Malikate который час?",
        "Позови Malikita.",
        "Мали Кит.",
    ):
        assert persona.is_addressed_in(heard), heard


def test_an_update_renames_him_and_he_stays_the_active_one():
    """1.0.0 called him Mortimer (case DL6)."""
    import pytest

    imported = pytest.importorskip("companion.persona.imported")
    from companion.persona import load_persona
    from companion.prefs import get_preferences

    prefs = get_preferences()
    before = {**him_as_added(), "name": "Mortimer", "aliases": ["Мортимер"]}
    imported.add_character(prefs, "dark-lord", "mortimer", **before)
    prefs.switch("mortimer")
    imported.add_character(prefs, "dark-lord", "mortimer", **him_as_added())
    assert prefs.active_profile == "mortimer"
    persona = load_persona("mortimer")
    assert persona.name == "Malikith"
    assert persona.is_addressed_in("Позови Маликита") and not persona.is_addressed_in("Мортимер")
