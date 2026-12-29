"""Cities, a word game by voice: each city starts with the last letter of the one before.

She hosts and plays along. The plugin keeps what a model forgets: the cities
already named, the letter that comes next, whose turn it is, and the score.
Whether a city exists is hers to judge. Players are told apart with
`speaker(params)` (SDK 1.10), so friends in a Discord voice channel each
have their own turn and score.
"""

from aiko.sdk import PluginContext, speaker
from pipecat.services.llm_service import FunctionCallParams

HER = "her"
STRIKES = 3
# Letters no city starts with: the next city starts with the letter before them.
SKIPPED = set("ьъыйё")

_game: dict | None = None


def normal(city: str) -> str:
    return " ".join(city.lower().replace("ё", "е").split()).strip(" .,!?\"'«»")


def next_letter(city: str) -> str:
    """The letter the next city must start with: the last one that cities start with."""
    for letter in reversed(normal(city)):
        if letter.isalpha() and letter not in SKIPPED:
            return letter
    return ""


def start(her_name: str = "") -> dict:
    global _game
    _game = {"used": [], "letter": "", "players": {}, "order": [], "turn": 0, "her": her_name, "last": ("", "")}
    return {"started": True, "rules": "name a real city on the last letter; no repeats; 3 misses and you are out"}


def _player(game: dict, key: str, name: str) -> dict:
    players = game["players"]
    if key not in players:
        players[key] = {"name": name or key, "cities": 0, "misses": 0, "out": False}
        game["order"].append(key)
    elif name:
        players[key]["name"] = name
    return players[key]


def _in_play(game: dict) -> list[str]:
    return [k for k in game["order"] if not game["players"][k]["out"]]


def _whose_turn(game: dict) -> str:
    playing = _in_play(game)
    return playing[game["turn"] % len(playing)] if playing else ""


def _advance(game: dict, key: str) -> None:
    playing = _in_play(game)
    if key in playing:
        game["turn"] = (playing.index(key) + 1) % len(playing)


def _winner(game: dict) -> dict | None:
    playing = _in_play(game)
    if len(game["order"]) > 1 and len(playing) == 1:
        return {"winner": game["players"][playing[0]]["name"]}
    return None


def _missing_turn(game: dict, key: str, city: str) -> dict | None:
    """The other side's city was said aloud but never recorded (CI7): ask for it, nobody loses a try."""
    last, named = game["last"]
    if last != key or normal(city) in game["used"]:
        return None
    if key == HER:
        ask = (
            f"your own «{named}» is the last city in the game. If the player has named one since, "
            "call cities_move with it first, then cities_my_move with your answer to it"
        )
    elif set(_in_play(game)) - {key, HER}:
        return None  # two people: the order of turns is theirs
    else:
        ask = (
            f"the player's «{named}» is the last city in the game, your answer to it is missing. If you said one "
            "aloud, call cities_my_move with it, then cities_move with this city again; if not, answer now"
        )
    return {"accepted": False, "reason": ask, "letter": game["letter"].upper()}


def move(key: str, name: str, city: str) -> dict:
    """One player names a city. Returns what happened and what comes next."""
    if _game is None:
        # A city named before the game was started starts it (CI1: she said
        # «Начну сам» and never called cities_start; the city was refused).
        start()
    game = _game
    assert game is not None
    player = _player(game, key, name)
    if player["out"]:
        return {"accepted": False, "reason": f"{player['name']} is out of the game"}
    turn = _whose_turn(game)
    if turn and turn != key and len(_in_play(game)) > 2:
        return {"accepted": False, "reason": f"it is {game['players'][turn]['name']}'s turn"}
    missing = _missing_turn(game, key, city)
    if missing:
        return missing
    said = normal(city)
    problem = ""
    if not said:
        problem = "no city named"
    elif said in game["used"]:
        problem = f"{city} was already named"
    elif game["letter"] and not said.startswith(game["letter"]):
        problem = f"must start with «{game['letter'].upper()}»"
    if problem:
        if key == HER:
            return {"accepted": False, "reason": problem, "letter": game["letter"].upper()}
        player["misses"] += 1
        if player["misses"] >= STRIKES:
            player["out"] = True
        return {
            "accepted": False,
            "reason": problem,
            "misses": player["misses"],
            "out": player["out"],
            "letter": game["letter"].upper(),
            **(_winner(game) or {}),
        }
    game["used"].append(said)
    game["letter"] = next_letter(said)
    game["last"] = (key, city)
    player["cities"] += 1
    _advance(game, key)
    result = {
        "accepted": True,
        "next_letter": game["letter"].upper(),
        "named_so_far": len(game["used"]),
        "next_turn": game["players"][_whose_turn(game)]["name"] if _in_play(game) else "",
    }
    if key == HER:
        # CI2: after her city she read this aloud and named a second one
        # that the game never saw. Her turn is over until a player answers.
        result["now"] = f"your turn is over: wait for a city on «{result['next_letter']}»"
    return result


def give_up(key: str, name: str) -> dict:
    game = _game
    if game is None:
        return {"error": "no game"}
    _player(game, key, name)["out"] = True
    return {"out": True, **(_winner(game) or {})}


def score() -> dict:
    game = _game
    if game is None:
        return {"error": "no game"}
    table = sorted(game["players"].values(), key=lambda p: (-p["cities"], p["misses"]))
    return {"named": len(game["used"]), "letter": game["letter"].upper(), "players": table}


def finish() -> dict:
    global _game
    result = score()
    _game = None
    return result


def _who(params) -> tuple[str, str]:
    found = speaker(params)
    return (found.key, found.name) if found and found.key else ("player", "")


async def cities_start(params: FunctionCallParams, first_city: str = ""):
    """Start a new game of Cities (Города): you host it and play along.

    Call it as soon as someone asks to play Cities (Города) or a word game,
    before you say anything about the game. Then tell the rules in one
    sentence and say your first city. A bare «давай поиграем» while another
    game is open in the app means that game: do not start Cities over it.

    Args:
        first_city: The city you open with, e.g. "Одесса". Your own cities are
            only from Ukraine, the European Union, Britain, Turkey, China,
            Japan, India, Africa, Australia or the Americas. It counts as
            your move, so the player answers on its last letter.
    """
    result = start()
    if first_city:
        # CI2 (2026-12-21): it was said but never recorded, so the
        # game and her words went apart from the first turn.
        result["your_city"] = move(HER, "you", first_city)
    await params.result_callback(result)


async def cities_move(params: FunctionCallParams, city: str):
    """Record the city a player just named in the Cities game.

    Call it for every city a person says during the game. Only real cities
    count: if the city does not exist, do not call this, say so instead.
    When it is accepted, answer with your own city on `next_letter` via
    cities_my_move.

    Args:
        city: The city as the person said it, e.g. "Полтава".
    """
    key, name = _who(params)
    await params.result_callback(move(key, name, city))


async def cities_my_move(params: FunctionCallParams, city: str):
    """Your own turn in Cities: the city you name. If it is refused, do what the reason says.

    Call it every time, before you say your city: a city only said aloud is
    not in the game, and the next one is refused.

    Args:
        city: A real city on the required letter, e.g. "Амстердам". Your own
            cities are only from Ukraine, the European Union, Britain, Turkey,
            China, Japan, India, Africa, Australia or the Americas; the
            players may name any.
    """
    await params.result_callback(move(HER, "you", city))


async def cities_give_up(params: FunctionCallParams):
    """The person who spoke gives up in Cities (cannot think of a city)."""
    key, name = _who(params)
    await params.result_callback(give_up(key, name))


async def cities_score(params: FunctionCallParams):
    """The Cities score so far: how many cities each player named."""
    await params.result_callback(score())


async def cities_end(params: FunctionCallParams):
    """End the Cities game: the final score. Name the winner warmly.

    Call it whenever the game stops: someone says «хватит» or «давай
    закончим», or you are about to say the game is over. Until it is called
    the game stays open.
    """
    await params.result_callback(finish())


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    for tool in (cities_start, cities_move, cities_my_move, cities_give_up, cities_score, cities_end):
        ctx.add_tool(tool)
    ctx.add_game(
        "cities",
        {"en": "Cities", "uk": "Міста", "ru": "Города", "es": "Ciudades", "ja": "都市しりとり"},
        {
            "en": "Each city starts with the last letter of the one before; no repeats",
            "uk": "Кожне місто на останню літеру попереднього, без повторів",
            "ru": "Каждый город на последнюю букву предыдущего, без повторов",
            "es": "Cada ciudad empieza por la última letra de la anterior; sin repetir",
            "ja": "前の都市の最後の文字で始まる都市を言う。繰り返しなし",
        },
        max_players=8,
    )
