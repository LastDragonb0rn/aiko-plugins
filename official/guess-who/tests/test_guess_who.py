"""Guess who I am: her kept secret, guesses by speaker, both ways round (case C27)."""

import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace

_spec = importlib.util.spec_from_file_location(
    "official_guess_who", Path(__file__).resolve().parents[1] / "server" / "guess_who" / "__init__.py"
)
gw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gw)


def test_she_thinks_keeps_the_secret_and_the_right_guesser_scores():
    gw.finish()
    assert "error" in gw.start(gw.SHE_THINKS)
    gw.start(gw.SHE_THINKS, "Шерлок Холмс")
    assert gw.question()["secret"] == "Шерлок Холмс"
    assert not gw.guess("speaker:2", "Женя", "Ватсон")["right"]
    won = gw.guess("speaker:1", "Назар", "холмс")
    assert won["right"] and won["points"] == 1 and won["questions"] == 1
    assert gw.score()["players"][0]["name"] == "Назар"


def test_they_think_counts_her_questions_and_guesses():
    gw.finish()
    gw.start(gw.THEY_THINK)
    assert "secret" not in gw.question()
    assert gw.guess("her", "you", "Гарри Поттер")["recorded"]
    assert not gw.she_guessed(False)["you_won"]
    assert gw.she_guessed(True)["you_won"]
    assert gw.finish()["players"][0]["name"] == "you"


def test_questions_run_out_and_reveal_tells_who():
    gw.finish()
    gw.start(gw.SHE_THINKS, "Наполеон")
    for _ in range(gw.MAX_QUESTIONS):
        last = gw.question()
    assert last["over"]
    assert gw.reveal()["secret"] == "Наполеон"


def test_same_name_matching():
    assert gw.same("Пушкин", "Александр Пушкин")
    assert gw.same("александр сергеевич пушкин", "Пушкин")
    assert not gw.same("", "Пушкин")


def test_registers_a_game_and_reads_the_speaker():
    from aiko.sdk import PluginConfig, PluginContext

    ctx = PluginContext(plugin_id="guess-who", config=PluginConfig())
    gw.register(ctx)
    assert set(ctx.games) == {"guess_who"}
    # Core reads the pitch in the character's gender (SDK 1.15, case D119).
    from aiko.sdk import gendered

    pitch = ctx.games["guess_who"].pitch
    assert "он загадывает" in gendered(pitch["ru"], "male")
    assert "він загадує" in gendered(pitch["uk"], "male")
    assert "he thinks" in gendered(pitch["en"], "male")
    gw.finish()
    gw.start(gw.SHE_THINKS, "Гагарин")
    answers = []

    async def result_callback(result):
        answers.append(result)

    params = SimpleNamespace(result_callback=result_callback, speaker={"key": "speaker:4", "name": "Сергей Великий", "sure": True})
    asyncio.run(gw.guess_try(params, "Юрий Гагарин"))
    assert answers[-1]["right"] and gw.score()["players"][0]["name"] == "Сергей Великий"


def test_the_tools_say_when_to_start_end_and_whom_questions_ask_about():
    """GW1-GW3: start at once (she thinks by default), questions are about the secret, end on «хватит»."""
    assert "don't ask who goes first" in gw.guess_start.__doc__
    assert "never about" in gw.guess_question.__doc__
    assert "хватит" in gw.guess_end.__doc__
