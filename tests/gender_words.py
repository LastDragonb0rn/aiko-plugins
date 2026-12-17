"""Which words of a Russian or Ukrainian text mark the speaker's gender.

A copy of Aiko's `server/tests/gender_words.py` (LastDragonb0rn/aisuka), for
`test_plugin_gender.py`. A dictionary (pymorphy3, a dev dependency) tells a
past-tense verb or a short adjective of one gender ("сказала", "готова",
"уверен") from everything else, so the check needs no hand-kept word list.

Not marked: `{female|male}` choices (Core resolves them for the active
character, SDK 1.15), and quoted speech in «...» (somebody else's line).
"""
from __future__ import annotations

import re
from functools import cache

import pymorphy3

CHOICE = re.compile(r"\{[^{}|\n]*\|[^{}|\n]*\}")
QUOTED = re.compile(r"«[^»]*»")
WORD = re.compile(r"[а-яёіїєґʼ'’-]+", re.IGNORECASE)

# Ukrainian has no short adjectives, so its predicate words are listed.
UK_PREDICATES = {
    "female": {"сама", "готова", "повинна", "рада", "впевнена", "зайнята", "згодна", "певна"},
    "male": {"сам", "готовий", "повинен", "радий", "впевнений", "зайнятий", "згоден", "певен"},
}


@cache
def _analyzer(language: str) -> pymorphy3.MorphAnalyzer:
    return pymorphy3.MorphAnalyzer(lang=language)


@cache
def gender_of_word(word: str, language: str = "ru") -> str | None:
    """'female' or 'male' when the word marks a gender, else None."""
    word = word.lower()
    if language == "uk":
        for gender, words in UK_PREDICATES.items():
            if word in words:
                return gender
    found: set[str] = set()
    for parse in _analyzer(language).parse(word):
        if language == "ru" and parse.score < 0.3:
            continue
        tag = parse.tag
        verb = tag.POS == "VERB" and "past" in tag
        short = language == "ru" and tag.POS in ("ADJS", "PRTS")
        if not (verb or short) or "plur" in tag:
            continue
        if "femn" in tag:
            found.add("female")
        if "masc" in tag:
            found.add("male")
    return found.pop() if len(found) == 1 else None


def gendered_words(text: str, language: str = "ru") -> list[tuple[str, str]]:
    """`(word, gender)` for each word of `text` that marks a gender."""
    text = QUOTED.sub(" ", CHOICE.sub(" ", text))
    out = []
    for word in WORD.findall(text):
        gender = gender_of_word(word.strip("-'’ʼ"), language)
        if gender:
            out.append((word, gender))
    return out


def choices(text: str) -> list[tuple[str, str]]:
    """Each `{female|male}` choice of `text` as its two whole words."""
    out = []
    for match in CHOICE.finditer(text):
        start, end = match.span()
        head = re.findall(r"[\w’']*$", text[:start])[0]
        tail = re.findall(r"^[\w’']*", text[end:])[0]
        female, male = match.group(0)[1:-1].split("|")
        out.append((head + female + tail, head + male + tail))
    return out
