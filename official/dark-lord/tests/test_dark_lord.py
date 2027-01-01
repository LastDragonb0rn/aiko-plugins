"""Mortimer arrives whole: who he is, his voice, his colour (case DL1)."""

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


def mortimer() -> dict:
    ctx = Context()
    plugin.register(ctx)
    assert list(ctx.characters.added) == ["mortimer"]
    return ctx.characters.added["mortimer"]


def test_he_is_a_whole_character():
    him = mortimer()
    assert (him["name"], him["gender"]) == ("Mortimer", "male")
    assert him["instruction"].startswith("Ты — Мортимер")
    assert him["greeting"] and him["voice"] and him["orb"]
    assert {"Мортимер", "Мортімер", "Mortimer"} <= set(him["aliases"])


def test_he_is_bundled_so_the_persons_changes_stay():
    assert mortimer()["bundled"] is True


def test_his_instruction_keeps_the_rules_every_character_needs():
    text = " ".join(mortimer()["instruction"].split())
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

    added = imported.add_character(get_preferences(), "dark-lord", "mortimer", **mortimer())
    assert added is not None
    persona = load_persona("mortimer")
    assert (persona.name, persona.voice, persona.orb_color) == ("Mortimer", "eng_m4", "#e0486e")
    assert "несостоявшийся повелитель" in persona.system_instruction
    assert "{" not in persona.system_instruction
    assert persona.is_addressed_in("Мортимер, что с погодой?")
    assert "mortimer" in get_preferences().profiles()
