"""Chess with her, by voice or on a 3D board.

The person says a move; the model passes it to `chess_move` in whatever
notation it heard (`e4`, `Nf3`, `e2e4`, `O-O`), the engine checks it, plays
hers, and hands back the board so she can talk about the game. One game at
a time, kept in memory. A "Chess" tile shows whose move it is.

The "Chess" app (SDK 1.8) shows the same game on a 3D board inside the Aiko
app, where two little players carry the pieces: the page is `board.html`,
built from `official/chess/page`. A move made on the board is told to her
so she can talk about it.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import random
from pathlib import Path

from aiko.sdk import PluginContext, Sensor
from pipecat.services.llm_service import FunctionCallParams

from .engine import Board, best_move

PAGE = Path(__file__).with_name("board.html")

_state: dict = {"board": None, "her_white": False, "level": "normal", "result": "", "moves": []}
_ctx: PluginContext | None = None
_rng = random.Random()


def _summary(board: Board) -> dict:
    her_white = _state["her_white"]
    return {
        "board": board.text(white_bottom=not her_white),
        "board_note": "upper case = white, lower case = black, '.' = empty",
        "you_play": "black" if her_white else "white",
        "she_plays": "white" if her_white else "black",
        "moves": " ".join(board.history[-12:]),
        "check": board.in_check(),
        "result": _state["result"],
    }


def _entry(uci: str, san: str, by: str, took: str) -> dict:
    """One move as the board shows it; `took` is the piece it captured, if any."""
    entry = {"uci": uci, "san": san, "by": by}
    if took:
        entry["took"] = took.upper()
    return entry


def _taken(board: Board, chosen) -> str:
    """The piece a move takes, before it is played; en passant takes the pawn it passes."""
    took = board.squares[chosen.end]
    piece = board.squares[chosen.start].upper()
    if not took and piece == "P" and (chosen.end - chosen.start) % 8 != 0:
        took = "P"
    return took


def _finish(board: Board) -> None:
    outcome = board.outcome()
    if outcome == "checkmate":
        # The side to move is mated; the one who moved last won.
        winner_white = not board.white_to_move
        _state["result"] = "she won" if winner_white == _state["her_white"] else "the person won"
    elif outcome:
        _state["result"] = "draw"


def _her_turn(board: Board) -> str:
    if _state["result"] or board.white_to_move != _state["her_white"]:
        return ""
    chosen = best_move(board, _state["level"], _rng)
    took = _taken(board, chosen)
    played = board.play(chosen)
    _state["moves"].append(_entry(chosen.uci, played, "her", took))
    _finish(board)
    return played


def new_game(person_plays: str = "white", level: str = "normal") -> dict:
    """Start a game; returns her first move when she has white."""
    board = Board.start()
    _state.update(board=board, her_white=person_plays.lower() == "black", result="", moves=[])
    _state["level"] = level if level in ("easy", "normal", "hard") else "normal"
    her = _her_turn(board)
    return {**_summary(board), "her_move": her, **_words(_state["moves"][-1:])}


def move(text: str) -> dict:
    """The person's move, then hers."""
    board: Board | None = _state["board"]
    if board is None:
        return {"error": "no game: start one with chess_new_game"}
    if _state["result"]:
        return {"error": "the game is over", **_summary(board)}
    if board.white_to_move == _state["her_white"]:
        return {"error": "it is her move", **_summary(board)}
    chosen = board.parse(text)
    if chosen is None:
        legal = sorted(board.san(m) for m in board.legal_moves())
        return {
            "error": f"not a legal move: {text}",
            "legal_moves": " ".join(legal),
            **_summary(board),
        }
    before = len(_state["moves"])
    took = _taken(board, chosen)
    yours = board.play(chosen)
    _state["moves"].append(_entry(chosen.uci, yours, "you", took))
    _finish(board)
    her = _her_turn(board)
    done = {"your_move": yours, "her_move": her, **_summary(board)}
    return {**done, **_words(_state["moves"][before:])}


def _words(moves: list[dict]) -> dict:
    """The moves just played, told in pieces from her side, and the ask not to name squares."""
    words = {"note": NO_SQUARES}
    for m in moves:
        words["her_move_words" if m["by"] == "her" else "your_move_words"] = move_words(m)
    return words


def board_state() -> dict:
    """What the 3D board shows: every square, whose move, the moves and who made them."""
    board: Board | None = _state["board"]
    if board is None:
        board = Board.start()
        _state.update(board=board, her_white=False, result="", moves=[])
    person_moves = board.white_to_move != _state["her_white"] and not _state["result"]
    return {
        "squares": list(board.squares),
        "her_white": _state["her_white"],
        "white_to_move": board.white_to_move,
        "moves": list(_state["moves"]),
        "legal": sorted(m.uci for m in board.legal_moves()) if person_moves else [],
        "result": _state["result"],
        "check": board.in_check() and not _state["result"],
        "walk": _settings["walk"],
        "sound": _settings["sound"],
    }


# How often she says something about an ordinary move: a person playing
# chess talks now and then, not after every move.
CHAT_CHANCE = 0.5
# Pieces whose loss is worth a word.
# Seconds the board takes to show the moves with walking on, so she speaks
# about a move once it has been seen.
SHOW_S = {True: 5.0, False: 1.5}

_settings: dict = {"walk": True, "sound": True}
_telling: set = set()  # news on its way to her, kept alive until sent


def _settings_file():
    return _ctx.data_dir / "settings.json" if _ctx is not None else None


def _load_settings() -> None:
    path = _settings_file()
    try:
        if path is not None and path.exists():
            _settings.update(json.loads(path.read_text("utf-8")))
    except (OSError, ValueError):
        pass


def _save_settings() -> None:
    path = _settings_file()
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(_settings), "utf-8")
    except OSError:
        pass


async def _tell_her(text: str, *, speak: bool = True, delay_s: float = 0.0) -> None:
    """Let her see what happened on the board; quiet when no conversation runs.

    `speak` False adds it to what she knows without asking for a reply.
    """
    if _ctx is None:
        return
    if delay_s:
        await asyncio.sleep(delay_s)
    # The board picks its own moments (always on a check, now and then on a
    # quiet move), so the Director's debounce must not drop them (SDK 1.9).
    takes = inspect.signature(_ctx.publish).parameters
    newer = "paced" in takes or any(p.kind is p.VAR_KEYWORD for p in takes.values())
    paced = {"paced": True} if newer else {}
    try:
        await _ctx.publish(text, kind="board", ttl_s=60, requires_reply=speak, **paced)
    except RuntimeError:
        pass


# Asked of her wherever she talks about the game: squares are for the board,
# not for talk (NZ, 2026-12-18: "she must not say coordinates like H6").
NO_SQUARES = (
    "Talk about the pieces and what happened; never name a square or use "
    "chess notation out loud."
)

# The end of a game as she hears it: "you" is her.
RESULT_FOR_HER = {"she won": "you won", "she won (the person resigned)": "you won, the person resigned"}


def move_words(m: dict) -> str:
    """One move in words, from her side of the board: "You" is her, and every
    piece says whose it is. No squares (NZ, 2026-12-18: "I took her knight,
    she thinks I gave my knight away"; "she must not say coordinates")."""
    hers = m["by"] != "you"
    who, own, other = ("You", "your", "the person's") if hers else ("The person", "their", "your")
    san = m["san"]
    if san.startswith("O-O"):
        side = "queenside" if san.startswith("O-O-O") else "kingside"
        line = f"{who} castled {side}"
    else:
        piece = PIECE_NAMES[san[0]] if san[0] in "KQRBN" else "pawn"
        if m.get("took"):
            line = f"{who} took {other} {PIECE_NAMES[m['took']]} with {own} {piece}"
        elif "=" in san:
            line = f"{who} moved a pawn to the last rank"
        elif piece == "pawn":
            line = f"{who} moved a pawn"
        else:
            line = f"{who} moved {own} {piece}"
        if "=" in san:
            line += f", and it became a {PIECE_NAMES[san.split('=')[1][0]]}"
    if san.endswith("#"):
        line += " - checkmate"
    elif san.endswith("+"):
        line += " - check"
    return line + "."


def board_news(moves: list[dict], result: str, rng: random.Random = _rng) -> tuple[str, bool]:
    """What she is told about the latest moves, and whether to answer out loud.

    She always reacts to a check, a mate, the end of the game or any piece
    taken; about a quiet move she says something one time in two,
    like a person at the board.
    """
    lines = [move_words(m) for m in moves]
    worth = bool(result) or any(m.get("took") or m["san"][-1:] in "+#" for m in moves)
    if result:
        lines.append(f"The game is over: {RESULT_FOR_HER.get(result, result)}.")
    speak = worth or rng.random() < CHAT_CHANCE
    ask = (
        " React the way you would at a real board, in your own character, in one short line."
        if speak
        else " Just keep it in mind; no need to answer."
    )
    return "On the 3D chess board: " + " ".join(lines) + ask + " " + NO_SQUARES, speak


PIECE_NAMES = {"P": "pawn", "N": "knight", "B": "bishop", "R": "rook", "Q": "queen", "K": "king"}


async def app_call(request: dict) -> dict:
    """The 3D board's requests: {"op": "state" | "move" | "new" | "settings", ...}."""
    op = request.get("op")
    if op == "settings":
        for key in ("walk", "sound"):
            if isinstance(request.get(key), bool):
                _settings[key] = request[key]
                _save_settings()
        return board_state()
    if op == "new":
        new_game(str(request.get("person_plays") or "white"), _state["level"])
        await _tell_her(
            "The person started a new chess game with you on the 3D board. Say something short to start."
        )
        return board_state()
    if op == "move":
        uci = str(request.get("uci") or "")
        before = len(_state["moves"])
        done = await asyncio.to_thread(move, uci)
        if "error" in done:
            return {**board_state(), "error": done["error"]}
        text, speak = board_news(_state["moves"][before:], done["result"])
        task = asyncio.get_running_loop().create_task(
            _tell_her(text, speak=speak, delay_s=SHOW_S[bool(_settings["walk"])])
        )
        _telling.add(task)
        task.add_done_callback(_telling.discard)
        return board_state()
    return board_state()


class BoardWatch(Sensor):
    """Keeps the plugin able to tell her about board moves while a conversation runs."""

    name = "chess board"

    async def run(self, ctx: PluginContext) -> None:
        await asyncio.Event().wait()


async def chess_new_game(
    params: FunctionCallParams, person_plays: str = "white", level: str = "normal"
):
    """Start a new game of chess with the person; any game in progress is dropped.

    Args:
        person_plays: "white" or "black", the side the person takes.
        level: "easy", "normal" or "hard": how well she plays.
    """
    await params.result_callback(new_game(person_plays, level))


async def chess_move(params: FunctionCallParams, move_text: str):
    """Play the person's chess move, then make hers; returns both and the board.

    Say what happened in pieces ("I took your knight with my bishop"), as
    `her_move_words` and `your_move_words` tell it; never name a square or use
    chess notation out loud.

    Args:
        move_text: The person's move in algebraic notation, e.g. "e4", "Nf3", "exd5", "O-O", "e7e8q". Pieces are K Q R B N in English letters.
    """
    await params.result_callback(move(move_text))


async def chess_board(params: FunctionCallParams):
    """Show the current chess game: the board, the recent moves, the result if over."""
    board = _state["board"]
    await params.result_callback(_summary(board) if board else {"error": "no game in progress"})


async def chess_resign(params: FunctionCallParams):
    """The person resigns the chess game."""
    board = _state["board"]
    if board is None or _state["result"]:
        await params.result_callback({"error": "no game in progress"})
        return
    _state["result"] = "she won (the person resigned)"
    await params.result_callback(_summary(board))


async def chess_tile() -> dict:
    """The "Chess" tile: whose move, and the last moves."""
    board = _state["board"]
    if board is None:
        return {"value": "—", "caption": ""}
    if _state["result"]:
        value = _state["result"]
    else:
        value = "her move" if board.white_to_move == _state["her_white"] else "your move"
    return {"value": value, "caption": " ".join(board.history[-6:])}


# The page's buttons she may point at, each marked `data-aiko` in page/index.html.
PLACES = {
    "new_white": {"en": "New game as white", "uk": "Нова партія білими", "ru": "Новая партия белыми"},
    "new_black": {"en": "New game as black", "uk": "Нова партія чорними", "ru": "Новая партия чёрными"},
    "sound": {"en": "Sound", "uk": "Звук", "ru": "Звук"},
    "animations": {"en": "Animations", "uk": "Анімації", "ru": "Анимации"},
}


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    _load_settings()
    ctx.add_tool(chess_new_game)
    ctx.add_tool(chess_move)
    ctx.add_tool(chess_board)
    ctx.add_tool(chess_resign)
    ctx.add_widget("game", {"en": "Chess", "uk": "Шахи", "ru": "Шахматы"}, chess_tile)
    ctx.add_sensor(BoardWatch())
    if PAGE.exists():
        title = {"en": "Chess", "uk": "Шахи", "ru": "Шахматы"}
        page = PAGE.read_text("utf-8")
        try:
            # SDK 1.16: spots of the page she may point at ("where do I start a new game?").
            ctx.add_app("board", title, page, app_call, places=PLACES)
        except TypeError:
            ctx.add_app("board", title, page, app_call)
