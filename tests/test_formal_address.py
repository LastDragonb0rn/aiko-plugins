"""The store and the plugins' own pages speak to the user with «ви» / «вы».

The Aiko App addresses the user formally in Ukrainian and Russian (aisuka
case M120, `app/packages/ui/test/formalAddress.test.ts`), so a plugin's name
and description in the store, and the words on its own page in the app,
do too (aisuka case M150). Seen on the tablet 2026-12-18: «Поки ти відійшов»,
«Вона читає твої книжки».

Checked: every listing's `name` and `description` (`plugins/<id>/plugin.json`),
and the uk/ru texts of the official plugins' pages (`page.html`, the chess
page's `words.ts`). Quoted speech («почитай мені…») is what the user says to
her, so it is left out; so is what a plugin tells the character (a prompt
says «ты» to the model, not to the user), which lives in server code and is
not read here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LISTINGS = ROOT / "plugins"
OFFICIAL = ROOT / "official"

INFORMAL: dict[str, list[re.Pattern[str]]] = {
    "ru": [
        re.compile(r"^(ты|тебя|тебе|тобой|твой|твоя|твоё|твое|твои|твоего|твоей|твоих|твоим|твоими|твоему|твою)$"),
        # Second person singular: «выбираешь», «угадываешь», «справишься».
        re.compile(r"^[а-яё]{2,}(ешь|ёшь|ишь)(ся)?$"),
        # Imperatives to one person.
        re.compile(
            r"^(скажи|нажми|выбери|открой|введи|добавь|вставь|укажи|проверь|попробуй|запусти|включи|выключи"
            r"|подожди|сделай|посмотри|напиши|перейди|оставь|брось|создай|подключи|попроси|зажми|удерживай"
            r"|коснись|назови|позови|спроси|установи|обнови|перезапусти|скопируй|сохрани|отсканируй|клади"
            r"|положи|импортируй|переключайся|переключись|играй|загрузи)$"
        ),
    ],
    "uk": [
        re.compile(r"^(ти|тебе|тобі|тобою|твій|твоя|твоє|твої|твого|твоєї|твоїх|твоїм|твоїми|твоєму|твою)$"),
        re.compile(r"^[а-яіїєґ'’]{2,}(єш|еш|иш)(ся)?$"),
        re.compile(
            r"^(скажи|натисни|вибери|обери|відкрий|введи|додай|встав|вкажи|перевір|спробуй|запусти|увімкни"
            r"|вимкни|зачекай|зроби|подивись|подивися|напиши|перейди|залиш|кинь|створи|підключи|попроси"
            r"|затисни|утримуй|торкнись|торкнися|назви|поклич|запитай|встанови|онови|перезапусти|скопіюй"
            r"|збережи|відскануй|клади|поклади|імпортуй|перемикайся|перемкнися|перемкнись|грай|завантаж)$"
        ),
    ],
}


def words(text: str) -> list[str]:
    """The words of a text, leaving out quoted speech and {female|male} braces."""
    text = re.sub(r"«[^»]*»", " ", text)
    return [word for word in re.split(r"[^a-zа-яёіїєґ'’-]+", text.lower()) if word]


def informal_words(text: str, language: str) -> list[str]:
    return [word for word in words(text) if any(pattern.match(word) for pattern in INFORMAL[language])]


def listing_texts():
    """(plugin, field, language, text) for each listing's name and description."""
    for file in sorted(LISTINGS.glob("*/plugin.json")):
        data = json.loads(file.read_text(encoding="utf-8"))
        for field in ("name", "description"):
            for language in ("uk", "ru"):
                yield data["id"], field, language, data[field].get(language, "")


# A page's text table: `uk: { key: '…', … }` (page.html) or `{ uk: '…', ru: '…' }` (words.ts).
LANGUAGE_KEY = re.compile(r"\b(uk|ru):\s*")
QUOTED = re.compile(r"'((?:[^'\\]|\\.)*)'")


def strings_after(source: str, start: int) -> list[str]:
    """The quoted strings of the value at `start`: one string, or an object
    up to its closing brace (braces inside strings, like `{book}`, do not count)."""
    if source[start] == "'":
        return [QUOTED.match(source, start).group(1)]
    if source[start] != "{":
        return []
    found, depth, at = [], 0, start
    while at < len(source):
        if source[at] == "'":
            match = QUOTED.match(source, at)
            found.append(match.group(1))
            at = match.end()
            continue
        if source[at] == "{":
            depth += 1
        elif source[at] == "}":
            depth -= 1
            if depth == 0:
                break
        at += 1
    return found


def page_texts():
    """(plugin, file, language, text) for each uk/ru text on an official plugin's page."""
    files = sorted(OFFICIAL.glob("*/server/**/page.html")) + sorted(OFFICIAL.glob("*/page/words.ts"))
    for file in files:
        plugin = file.relative_to(OFFICIAL).parts[0]
        source = file.read_text(encoding="utf-8")
        for match in LANGUAGE_KEY.finditer(source):
            for text in strings_after(source, match.end()):
                yield plugin, file.name, match.group(1), text


def test_the_word_lists_catch_what_the_owner_saw():
    assert informal_words("Поки ти відійшов під час пошуку гри", "uk") == ["ти"]
    assert informal_words("Вона читає твої книжки", "uk") == ["твої"]
    assert informal_words("що імпортувати, обираєш ти", "uk") == ["обираєш", "ти"]
    assert informal_words("а ты угадываешь", "ru") == ["ты", "угадываешь"]
    assert informal_words("Клади файли EPUB у:", "uk") == ["клади"]
    # Formal address passes, and so does what the user says to her.
    assert informal_words("Поки ви відійшли, вона читає ваші книжки", "uk") == []
    assert informal_words("Попросіть її: «почитай мені книжку»", "uk") == []
    assert informal_words("Выбираете вы и отвечаете за это вы", "ru") == []


def test_pages_are_read():
    texts = list(page_texts())
    assert {"books", "character-cards", "chess"} <= {plugin for plugin, *_ in texts}
    # A placeholder in braces does not end the table early.
    assert ("books", "page.html", "uk", "Книжок ще немає.") in texts
    assert ("chess", "words.ts", "ru", "Вы выиграли!") in texts


@pytest.mark.parametrize("language", ["uk", "ru"])
def test_store_listings_address_the_user_formally(language):
    informal = [
        f"{plugin} {field}: {informal_words(text, language)} in {text!r}"
        for plugin, field, lang, text in listing_texts()
        if lang == language and informal_words(text, language)
    ]
    assert informal == []


@pytest.mark.parametrize("language", ["uk", "ru"])
def test_plugin_pages_address_the_user_formally(language):
    informal = [
        f"{plugin} {file}: {informal_words(text, language)} in {text!r}"
        for plugin, file, lang, text in page_texts()
        if lang == language and informal_words(text, language)
    ]
    assert informal == []
