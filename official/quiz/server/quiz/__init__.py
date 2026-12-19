"""A quiz by voice: she asks, the players answer, the plugin keeps score.

She makes up the questions on the topic people choose and judges the
answers; the plugin remembers what a model loses track of: which round it
is, the right answer to the open question (so she cannot drift), who has
how many points, and when the quiz is over. Players are told apart with
`speaker(params)` (SDK 1.10).
"""

from aiko.sdk import PluginContext, speaker
from pipecat.services.llm_service import FunctionCallParams

MAX_ROUNDS = 30

_quiz: dict | None = None


def start(topic: str, rounds: int = 5) -> dict:
    global _quiz
    rounds = max(1, min(MAX_ROUNDS, int(rounds or 5)))
    _quiz = {"topic": topic.strip(), "rounds": rounds, "round": 0, "open": None, "players": {}}
    return {"started": True, "topic": _quiz["topic"], "rounds": rounds}


def ask(question: str, answer: str) -> dict:
    quiz = _quiz
    if quiz is None:
        return {"error": "no quiz: call quiz_start first"}
    if quiz["round"] >= quiz["rounds"]:
        return {"error": "all rounds are played: call quiz_end"}
    quiz["round"] += 1
    quiz["open"] = {"question": question.strip(), "answer": answer.strip()}
    return {"round": quiz["round"], "of": quiz["rounds"]}


def answered(key: str, name: str, correct: bool) -> dict:
    """Someone answered the open question; she judged it `correct` or not."""
    quiz = _quiz
    if quiz is None or quiz["open"] is None:
        return {"error": "no open question: ask one with quiz_ask"}
    player = quiz["players"].setdefault(key, {"name": name or key, "points": 0})
    if name:
        player["name"] = name
    right = quiz["open"]["answer"]
    if correct:
        player["points"] += 1
        quiz["open"] = None
    left = quiz["rounds"] - quiz["round"]
    return {
        "correct": bool(correct),
        "right_answer": right,
        "points": player["points"],
        "question_still_open": quiz["open"] is not None,
        "rounds_left": left,
    }


def skip() -> dict:
    quiz = _quiz
    if quiz is None or quiz["open"] is None:
        return {"error": "no open question"}
    right = quiz["open"]["answer"]
    quiz["open"] = None
    return {"right_answer": right, "rounds_left": quiz["rounds"] - quiz["round"]}


def score() -> dict:
    quiz = _quiz
    if quiz is None:
        return {"error": "no quiz"}
    table = sorted(quiz["players"].values(), key=lambda p: -p["points"])
    return {"topic": quiz["topic"], "round": quiz["round"], "of": quiz["rounds"], "players": table}


def finish() -> dict:
    global _quiz
    result = score()
    if "players" in result and result["players"]:
        best = result["players"][0]["points"]
        result["winners"] = [p["name"] for p in result["players"] if p["points"] == best and best > 0]
    _quiz = None
    return result


def _who(params) -> tuple[str, str]:
    found = speaker(params)
    return (found.key, found.name) if found and found.key else ("player", "")


async def quiz_start(params: FunctionCallParams, topic: str, rounds: int = 5):
    """Start a voice quiz on a topic the people chose.

    Args:
        topic: What the questions are about, e.g. "космос" or "anything".
        rounds: How many questions, 1 to 30.
    """
    await params.result_callback(start(topic, rounds))


async def quiz_ask(params: FunctionCallParams, question: str, answer: str):
    """Record the question you are about to ask and its right answer, then ask it.

    Never say the answer out loud before someone answers or gives up.

    Args:
        question: The question as you will say it.
        answer: Its right answer, short.
    """
    await params.result_callback(ask(question, answer))


async def quiz_answer(params: FunctionCallParams, correct: bool):
    """Judge the answer the person who spoke just gave to the open question.

    Args:
        correct: Whether their answer means the same as the right answer.
    """
    key, name = _who(params)
    await params.result_callback(answered(key, name, correct))


async def quiz_skip(params: FunctionCallParams):
    """Nobody knows: close the open question and tell the right answer."""
    await params.result_callback(skip())


async def quiz_score(params: FunctionCallParams):
    """The quiz score so far."""
    await params.result_callback(score())


async def quiz_end(params: FunctionCallParams):
    """End the quiz: the final score and the winners. Congratulate them."""
    await params.result_callback(finish())


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    for tool in (quiz_start, quiz_ask, quiz_answer, quiz_skip, quiz_score, quiz_end):
        ctx.add_tool(tool)
    ctx.add_game(
        "quiz",
        {"en": "Quiz", "uk": "Вікторина", "ru": "Викторина", "es": "Trivial", "ja": "クイズ"},
        {
            "en": "Questions on any topic, a point for each right answer",
            "uk": "Питання на будь-яку тему, бал за кожну правильну відповідь",
            "ru": "Вопросы на любую тему, очко за каждый правильный ответ",
            "es": "Preguntas de cualquier tema, un punto por cada respuesta correcta",
            "ja": "どんなテーマでも質問、正解ごとに1点",
        },
        max_players=10,
    )
