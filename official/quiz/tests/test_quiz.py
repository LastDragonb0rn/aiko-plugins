"""The quiz: rounds, the kept answer, points by speaker, winners (case C27)."""

import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace

_spec = importlib.util.spec_from_file_location(
    "official_quiz", Path(__file__).resolve().parents[1] / "server" / "quiz" / "__init__.py"
)
quiz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(quiz)


def test_points_go_to_whoever_answered_right():
    quiz.start("космос", rounds=2)
    assert quiz.ask("Какая планета самая большая?", "Юпитер") == {"round": 1, "of": 2}
    wrong = quiz.answered("speaker:2", "Женя", False)
    assert wrong["question_still_open"] and wrong["points"] == 0
    right = quiz.answered("speaker:1", "Назар", True)
    assert right["points"] == 1 and right["right_answer"] == "Юпитер"
    assert "error" in quiz.answered("speaker:2", "Женя", True)  # already closed
    quiz.ask("Ближайшая звезда?", "Солнце")
    assert quiz.skip()["right_answer"] == "Солнце"
    assert "error" in quiz.ask("Ещё?", "Нет")  # rounds are over
    final = quiz.finish()
    assert final["winners"] == ["Назар"]


def test_rounds_are_bounded_and_tools_register_a_game():
    assert quiz.start("all", rounds=500)["rounds"] == quiz.MAX_ROUNDS
    from aiko.sdk import PluginConfig, PluginContext

    ctx = PluginContext(plugin_id="quiz", config=PluginConfig())
    quiz.register(ctx)
    assert set(ctx.games) == {"quiz"}
    answers = []

    async def result_callback(result):
        answers.append(result)

    quiz.ask("2+2?", "4")
    params = SimpleNamespace(result_callback=result_callback, speaker={"key": "speaker:9", "name": "Сергей Великий", "sure": True})
    asyncio.run(quiz.quiz_answer(params, True))
    assert quiz.score()["players"] == [{"name": "Сергей Великий", "points": 1}]
