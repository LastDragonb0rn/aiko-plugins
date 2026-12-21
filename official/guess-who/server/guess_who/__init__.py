"""Guess who I am: yes-or-no questions until someone names the character.

Two ways round. She thinks of someone and the players ask: the plugin keeps
her secret so she stays consistent, counts the questions and checks guesses.
Or a player thinks and she asks: the plugin counts her questions and
guesses. Players are told apart with `speaker(params)` (SDK 1.10), so the
one who guesses right gets the point.
"""

from aiko.sdk import PluginContext, speaker
from pipecat.services.llm_service import FunctionCallParams

MAX_QUESTIONS = 20
SHE_THINKS = "she_thinks"
THEY_THINK = "they_think"

_round: dict | None = None
_points: dict[str, dict] = {}


def normal(name: str) -> str:
    return " ".join(name.lower().replace("ё", "е").split()).strip(" .,!?\"'«»")


def same(guess: str, secret: str) -> bool:
    """A guess names the secret: the whole name, or its last word (a surname)."""
    g, s = normal(guess), normal(secret)
    if not g or not s:
        return False
    return g == s or g == s.split()[-1] or s in g


def start(mode: str, secret: str = "") -> dict:
    global _round
    if mode not in (SHE_THINKS, THEY_THINK):
        return {"error": f"mode is {SHE_THINKS} or {THEY_THINK}"}
    if mode == SHE_THINKS and not secret.strip():
        return {"error": "think of someone first and pass them as `secret`"}
    _round = {"mode": mode, "secret": secret.strip(), "questions": 0, "guesses": []}
    return {"started": True, "mode": mode, "questions_allowed": MAX_QUESTIONS}


def question() -> dict:
    r = _round
    if r is None:
        return {"error": "no round: call guess_start first"}
    r["questions"] += 1
    left = MAX_QUESTIONS - r["questions"]
    answer = {"questions": r["questions"], "left": max(0, left)}
    if r["mode"] == SHE_THINKS:
        answer["secret"] = r["secret"]  # so her yes or no stays true to it
    if left <= 0:
        answer["over"] = True
    return answer


def guess(key: str, name: str, said: str) -> dict:
    global _round
    r = _round
    if r is None:
        return {"error": "no round"}
    r["guesses"].append(said)
    if r["mode"] == THEY_THINK:
        return {"recorded": True, "your_guesses": len(r["guesses"]), "ask": "ask them if it is right"}
    if same(said, r["secret"]):
        player = _points.setdefault(key, {"name": name or key, "points": 0})
        player["points"] += 1
        secret, asked = r["secret"], r["questions"]
        _round = None
        return {"right": True, "secret": secret, "questions": asked, "points": player["points"]}
    return {"right": False, "questions": r["questions"], "left": MAX_QUESTIONS - r["questions"]}


def she_guessed(right: bool) -> dict:
    """In they_think: the player says whether her guess was right."""
    global _round
    r = _round
    if r is None or r["mode"] != THEY_THINK:
        return {"error": "not your guessing round"}
    if right:
        her = _points.setdefault("her", {"name": "you", "points": 0})
        her["points"] += 1
        asked = r["questions"]
        _round = None
        return {"you_won": True, "questions": asked}
    return {"you_won": False, "questions": r["questions"], "left": MAX_QUESTIONS - r["questions"]}


def reveal() -> dict:
    global _round
    r = _round
    if r is None:
        return {"error": "no round"}
    _round = None
    return {"secret": r["secret"], "questions": r["questions"]}


def score() -> dict:
    return {"players": sorted(_points.values(), key=lambda p: -p["points"])}


def finish() -> dict:
    global _round
    result = score()
    _points.clear()
    _round = None
    return result


def _who(params) -> tuple[str, str]:
    found = speaker(params)
    return (found.key, found.name) if found and found.key else ("player", "")


async def guess_start(params: FunctionCallParams, mode: str, secret: str = ""):
    """Start a round of "Guess who I am" (yes-or-no questions, up to 20).

    Call it as soon as someone asks to play, before you explain anything.
    When nobody said who thinks of the character, you think of one
    (she_thinks) and start at once; don't ask who goes first. When a player
    says they will think of someone («загадаю я», «я загадал», «угадывай»),
    call it with they_think before your first question (GW4).

    Args:
        mode: "she_thinks" when you think of someone and they ask, or
            "they_think" when a player thinks and you ask.
        secret: In she_thinks, the famous person or character you thought of.
            Never say it until someone guesses or they give up.
    """
    await params.result_callback(start(mode, secret))


async def guess_question(params: FunctionCallParams):
    """Count one yes-or-no question (theirs in she_thinks, yours in they_think).

    In she_thinks every question is about your secret character, never about
    you: «Это человек?» asks whether the character is a person.

    In she_thinks the result repeats your secret, so answer yes or no
    truthfully about it.
    """
    await params.result_callback(question())


async def guess_try(params: FunctionCallParams, name: str):
    """A guess at who it is: a player's guess in she_thinks, yours in they_think.

    Args:
        name: Who they (or you) think it is, e.g. "Шерлок Холмс".
    """
    key, who = _who(params)
    await params.result_callback(guess(key, who, name))


async def guess_was_right(params: FunctionCallParams, right: bool):
    """In they_think: the player told you whether your guess was right.

    Args:
        right: True when they said your guess is right.
    """
    await params.result_callback(she_guessed(right))


async def guess_reveal(params: FunctionCallParams):
    """They give up (or questions ran out): end the round and say who it was."""
    await params.result_callback(reveal())


async def guess_score(params: FunctionCallParams):
    """Who has guessed how many times this evening."""
    await params.result_callback(score())


async def guess_end(params: FunctionCallParams):
    """Stop playing: the final score. Name the best guesser.

    Call it whenever the game stops: someone says «хватит» or «давай
    закончим», or you are about to say the game is over. Until it is called
    the game stays open.
    """
    await params.result_callback(finish())


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    for tool in (guess_start, guess_question, guess_try, guess_was_right, guess_reveal, guess_score, guess_end):
        ctx.add_tool(tool)
    ctx.add_game(
        "guess_who",
        {"en": "Guess who I am", "uk": "Вгадай, хто я", "ru": "Угадай, кто я", "es": "Adivine quién soy", "ja": "私は誰でしょう"},
        {
            "en": "Yes-or-no questions until someone names the character; {she|he} thinks or guesses",
            "uk": "Питання «так чи ні», доки хтось не назве персонажа; {вона|він} загадує або вгадує",
            "ru": "Вопросы «да или нет», пока кто-то не назовёт персонажа; {она|он} загадывает или угадывает",
            "es": "Preguntas de sí o no hasta que alguien nombre al personaje; {ella|él} lo piensa o lo adivina",
            "ja": "誰かがキャラクターを当てるまで「はい・いいえ」で質問。出題も推理もします",
        },
        max_players=8,
    )
