"""Official plugins speak of the character in its gender (case D119 in aisuka).

The owner may switch Aiko to a male character (Jarvis), and Russian and
Ukrainian mark gender in the past tense, on short adjectives and in
pronouns. A plugin writes a line about the character once, with
`{female|male}` choices ("ты {сама|сам} нажа{ла|л}", "{она|он} загадывает"),
and Core resolves them for the active character (SDK 1.15): in what the
plugin publishes or tells the owner, in a game's title and pitch, and in the
plugin's name and description in the store.

This check finds, with a dictionary instead of word lists
(`gender_words.py`):

- a gendered verb or short adjective in an official plugin's Russian or
  Ukrainian string literal;
- a feminine pronoun ("она", "её", "вона", "her") in those strings and in
  the listings' names and descriptions (`plugins/<id>/plugin.json`);
- a `{female|male}` choice written male first, or with the same word twice.

A new failure means: write the word as a `{female|male}` choice, or, when it
is about a thing ("матч найден"), add it to the reviewed list below with the
thing named.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

from tests.gender_words import CHOICE, QUOTED, choices, gender_of_word, gendered_words

ROOT = Path(__file__).resolve().parents[1]
OFFICIAL = ROOT / "official"
LISTINGS = ROOT / "plugins"

# Gendered words in plugin strings that are about a thing: (plugin, word).
ABOUT_THINGS: set[tuple[str, str]] = {
    ("auto-accept", "нашёлся"),  # the match
    ("auto-accept", "найден"),
    ("auto-accept", "принят"),
}

# Feminine pronouns that are not about the character: (plugin, word).
PRONOUNS_NOT_HERS: set[tuple[str, str]] = {
    # The pronouns a SillyTavern card uses, counted to guess its gender.
    # (Shorter Cyrillic strings than three letters are not read at all.)
    ("character-cards", "она"),
}

FEMININE_PRONOUN = {
    "ru": re.compile(r"(?<!\w)(она|её|ее|ей|ней|неё|нее|нею|ею)(?!\w)", re.IGNORECASE),
    "uk": re.compile(r"(?<![\w'’])(вона|її|їй|неї|нею)(?![\w'’])", re.IGNORECASE),
    "en": re.compile(r"\b(she|her|hers|herself)\b", re.IGNORECASE),
}


def language_of(text: str) -> str:
    """'uk' when a letter only Ukrainian has is in the text, else 'ru'."""
    return "uk" if re.search(r"[іїєґ]", text, re.IGNORECASE) else "ru"


def looks_like_a_pattern(text: str) -> bool:
    return bool(re.search(r"\\b|\(\?|\[\^|\\w|\\s|\?:", text))


def plugin_strings():
    """(plugin, file:line, text) for each Cyrillic string literal of the
    official plugins' server code, docstrings and patterns left out."""
    for file in sorted(OFFICIAL.glob("*/server/**/*.py")):
        plugin = file.relative_to(OFFICIAL).parts[0]
        tree = ast.parse(file.read_text(encoding="utf-8"))
        docstrings = {
            id(node.body[0].value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
            and node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
        }
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in docstrings
                and re.search(r"[а-яёіїєґ]{3}", node.value, re.IGNORECASE)
                and not looks_like_a_pattern(node.value)
            ):
                where = f"{file.relative_to(ROOT).as_posix()}:{node.lineno}"
                yield plugin, where, node.value


def listing_texts():
    """(plugin, where, language, text) for each listing's name and description."""
    for file in sorted(LISTINGS.glob("*/plugin.json")):
        data = json.loads(file.read_text(encoding="utf-8"))
        for field in ("name", "description"):
            for language, text in (data.get(field) or {}).items():
                yield data["id"], f"{file.relative_to(ROOT).as_posix()} {field}.{language}", language, text


def pronouns(text: str, language: str) -> list[str]:
    bare = QUOTED.sub(" ", CHOICE.sub(" ", text))
    return [m.group(0) for m in FEMININE_PRONOUN[language].finditer(bare)]


def test_plugin_strings_have_no_bare_gendered_words():
    wrong = []
    for plugin, where, text in plugin_strings():
        language = language_of(text)
        for word, _gender in gendered_words(text, language):
            if (plugin, word.lower()) not in ABOUT_THINGS:
                wrong.append(f"{where}: {word} in {text[:60]!r}")
        for word in pronouns(text, language):
            if (plugin, word.lower()) not in PRONOUNS_NOT_HERS:
                wrong.append(f"{where}: {word} in {text[:60]!r}")
    assert wrong == [], "write these as {female|male} choices (SDK 1.15)"


def test_listings_speak_of_the_character_in_its_gender():
    wrong = []
    for plugin, where, language, text in listing_texts():
        if language in ("ru", "uk"):
            for word, _gender in gendered_words(text, language):
                if (plugin, word.lower()) not in ABOUT_THINGS:
                    wrong.append(f"{where}: {word}")
        if language in FEMININE_PRONOUN:
            wrong += [f"{where}: {word}" for word in pronouns(text, language)]
    assert wrong == [], "write these as {female|male} choices, e.g. {Она|Он}, {she|he}"


def all_texts():
    for _plugin, where, text in plugin_strings():
        yield where, language_of(text), text
    for _plugin, where, language, text in listing_texts():
        yield where, language, text


def test_every_choice_is_female_first_and_differs():
    wrong = []
    for where, language, text in all_texts():
        for female, male in choices(text):
            if language not in ("ru", "uk"):
                # No word lists for the others (en, es, ja): the two forms must differ.
                ok = female != male
            else:
                ok = (
                    female != male
                    and gender_of_word(female, language) != "male"
                    and gender_of_word(male, language) != "female"
                )
            if not ok:
                wrong.append(f"{where}: {{{female}|{male}}}")
    assert wrong == []


def test_every_reviewed_exception_still_exists():
    found = {(plugin, text.lower()) for plugin, _where, text in plugin_strings()}
    found |= {(plugin, text.lower()) for plugin, _where, _language, text in listing_texts()}
    stale = [
        f"{plugin}: {word}"
        for plugin, word in ABOUT_THINGS | PRONOUNS_NOT_HERS
        if not any(p == plugin and word in text for p, text in found)
    ]
    assert stale == []


# The detector itself, on lines like the ones it guards.
@pytest.mark.parametrize(
    "text, language, expected",
    [
        ("ты сама нажала «Принять»", "ru", [("нажала", "female")]),
        ("ты {сама|сам} нажа{ла|л}", "ru", []),
        ("вона загадує", "uk", []),
        ("я зберегла", "uk", [("зберегла", "female")]),
    ],
)
def test_the_detector_finds_gendered_words(text, language, expected):
    assert gendered_words(text, language) == expected


def test_the_pronoun_check_skips_choices():
    assert pronouns("она загадывает", "ru") == ["она"]
    assert pronouns("{она|он} загадывает", "ru") == []
    assert pronouns("{She|He} rolls dice", "en") == []
    assert pronouns("вона загадує", "uk") == ["вона"]
