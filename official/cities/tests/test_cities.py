"""The Cities game: letters, repeats, turns and strikes by speaker (case C27)."""

import asyncio
import re
import importlib.util
from pathlib import Path
from types import SimpleNamespace

_spec = importlib.util.spec_from_file_location(
    "official_cities", Path(__file__).resolve().parents[1] / "server" / "cities" / "__init__.py"
)
cities = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cities)


def test_the_next_letter_skips_soft_sign_and_y():
    assert cities.next_letter("Тернополь") == "л"
    assert cities.next_letter("Полтава") == "а"
    assert cities.next_letter("Ханой") == "о"
    assert cities.next_letter("Южный") == "н"


def test_a_game_with_her_checks_letters_and_repeats():
    cities.start()
    assert cities.move("speaker:1", "Назар", "Полтава")["next_letter"] == "А"
    assert cities.move(cities.HER, "you", "Полтава")["reason"] == "Полтава was already named"
    assert cities.move(cities.HER, "you", "Одесса")["reason"].startswith("must start")
    assert cities.move(cities.HER, "you", "Амстердам")["accepted"]
    missed = cities.move("speaker:1", "Назар", "Алупка")
    assert not missed["accepted"] and missed["misses"] == 1
    assert cities.move("speaker:1", "Назар", "Мариуполь")["accepted"]
    table = cities.finish()["players"]
    assert table[0]["name"] == "Назар" and table[0]["cities"] == 2


def test_friends_take_turns_and_three_misses_put_one_out():
    cities.start()
    cities.move("speaker:1", "Назар", "Полтава")
    cities.move("speaker:2", "Женя", "Алупка")
    cities.move(cities.HER, "you", "Амстердам")
    # Женя again out of turn: Назар is next.
    assert "Назар" in cities.move("speaker:2", "Женя", "Киев")["reason"]
    for _ in range(3):
        last = cities.move("speaker:1", "Назар", "Львов")
    assert last["out"]
    cities.give_up("speaker:2", "Женя")
    assert cities.score()["players"][0]["name"] in {"Назар", "Женя", "you"}


def test_tools_know_who_spoke_and_register_a_game():
    from aiko.sdk import PluginConfig, PluginContext

    ctx = PluginContext(plugin_id="cities", config=PluginConfig())
    cities.register(ctx)
    assert set(ctx.games) == {"cities"} and set(ctx.games["cities"].title) == {"en", "uk", "ru", "es", "ja"}
    answers = []

    async def result_callback(result):
        answers.append(result)

    asyncio.run(cities.cities_start(SimpleNamespace(result_callback=result_callback)))
    params = SimpleNamespace(result_callback=result_callback, speaker={"key": "speaker:5", "name": "Сергей", "sure": True})
    asyncio.run(cities.cities_move(params, "Измаил"))
    assert answers[-1]["accepted"] and answers[-1]["next_letter"] == "Л"
    assert cities.score()["players"][0]["name"] == "Сергей"


def test_a_city_named_before_the_start_starts_the_game():
    """CI1: she never called cities_start, and the city was refused as «no game»."""
    cities._game = None
    assert cities.move("speaker:1", "Назар", "Полтава")["accepted"]
    assert cities.score()["letter"] == "А"
    cities.finish()


def test_the_tools_say_when_to_start_and_end():
    """CI1/CI3: start before any word about the game, end whenever it stops."""
    assert "as soon as someone asks to play" in cities.cities_start.__doc__
    assert "хватит" in cities.cities_end.__doc__


def test_her_first_city_counts_and_her_turn_then_waits():
    """CI2 (2026-12-21): her opening city was never recorded; after
    her second one she named a third the game never saw."""
    calls = []
    params = SimpleNamespace(result_callback=lambda r: _record(calls, r))
    asyncio.run(cities.cities_start(params, first_city="Полтава"))
    assert calls[-1]["your_city"]["next_letter"] == "А"
    assert cities.move("speaker:1", "Назар", "Амстердам")["accepted"]
    mine = cities.move(cities.HER, "you", "Мелитополь")
    assert mine["now"].startswith("your turn is over") and "«Л»" in mine["now"]


async def _record(calls, result):
    calls.append(result)


def test_her_examples_and_her_own_cities():
    """CI5 (2026-12-23): she opened with the city her tool gave as an example, one the owner does not want from her."""
    for tool in (cities.cities_start, cities.cities_move, cities.cities_my_move):
        assert set(re.findall(r'e\.g\. "(\w+)"', tool.__doc__)) <= {"Одесса", "Полтава", "Амстердам"}
    for hers in (cities.cities_start, cities.cities_my_move):
        assert re.search(r"Your own\s+cities are\s+only from Ukraine", hers.__doc__)


def test_a_bare_lets_play_does_not_start_cities_over_another_game():
    """aisuka 6.5.5 live check 2026-12-24: «Сейчас поиграем» started Cities over
    open checkers and dominoes; the tool said to start on any ask to play."""
    doc = cities.cities_start.__doc__
    assert "asks to play Cities" in doc and "do not start Cities over it" in doc


def test_a_city_said_but_not_recorded_is_asked_for():
    """CI7 (live check 2026-12-29): she said «Вена» without recording it, and every
    city of the player after it was refused by the old letter, a try lost each time."""
    cities.start()
    cities.move("speaker:1", "Назар", "Львов")
    lost = cities.move("speaker:1", "Назар", "Анкара")
    assert not lost["accepted"] and "misses" not in lost
    assert "cities_my_move" in lost["reason"] and "«Львов»" in lost["reason"]
    assert cities.move(cities.HER, "you", "Вена")["accepted"]
    assert cities.move("speaker:1", "Назар", "Анкара")["accepted"]
    assert cities.score()["players"][0]["misses"] == 0


def test_her_answer_to_a_city_she_did_not_record_waits_for_it():
    """CI7: «Алжир» was not recorded, her «Роттердам» was refused by the letter and she said another."""
    cities.start()
    cities.move("speaker:1", "Назар", "Львов")
    cities.move(cities.HER, "you", "Вена")
    lost = cities.move(cities.HER, "you", "Роттердам")
    assert not lost["accepted"] and "call cities_move" in lost["reason"] and "«Вена»" in lost["reason"]
    assert cities.move("speaker:1", "Назар", "Алжир")["accepted"]
    assert cities.move(cities.HER, "you", "Роттердам")["accepted"]
