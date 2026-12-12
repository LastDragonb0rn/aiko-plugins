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
import random
from pathlib import Path

from pipecat.services.llm_service import FunctionCallParams

from aiko.sdk import PluginContext, Sensor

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
    played = board.play(chosen)
    _state["moves"].append({"uci": chosen.uci, "san": played, "by": "her"})
    _finish(board)
    return played


def new_game(person_plays: str = "white", level: str = "normal") -> dict:
    """Start a game; returns her first move when she has white."""
    board = Board.start()
    _state.update(board=board, her_white=person_plays.lower() == "black", result="", moves=[])
    _state["level"] = level if level in ("easy", "normal", "hard") else "normal"
    her = _her_turn(board)
    return {**_summary(board), "her_move": her}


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
    yours = board.play(chosen)
    _state["moves"].append({"uci": chosen.uci, "san": yours, "by": "you"})
    _finish(board)
    her = _her_turn(board)
    return {"your_move": yours, "her_move": her, **_summary(board)}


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
    }


async def _tell_her(text: str) -> None:
    """Let her see a move made on the board; quiet when no conversation runs."""
    if _ctx is None:
        return
    try:
        await _ctx.publish(text, kind="board", ttl_s=60)
    except RuntimeError:
        pass


async def app_call(request: dict) -> dict:
    """The 3D board's requests: {"op": "state" | "move" | "new", ...}."""
    op = request.get("op")
    if op == "new":
        new_game(str(request.get("person_plays") or "white"), _state["level"])
        await _tell_her("The person started a new chess game with you on the 3D board.")
        return board_state()
    if op == "move":
        uci = str(request.get("uci") or "")
        done = await asyncio.to_thread(move, uci)
        if "error" in done:
            return {**board_state(), "error": done["error"]}
        her = f" You answered {done['her_move']}." if done["her_move"] else ""
        result = f" Result: {done['result']}." if done["result"] else ""
        await _tell_her(
            f"On the chess board the person played {done['your_move']}.{her}{result}"
            f" Moves so far: {done['moves']}. Say something short about it."
        )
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


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    ctx.add_tool(chess_new_game)
    ctx.add_tool(chess_move)
    ctx.add_tool(chess_board)
    ctx.add_tool(chess_resign)
    ctx.add_widget("game", {"en": "Chess", "uk": "Шахи", "ru": "Шахматы"}, chess_tile)
    ctx.add_sensor(BoardWatch())
    if PAGE.exists():
        ctx.add_app(
            "board",
            {"en": "Chess", "uk": "Шахи", "ru": "Шахматы"},
            PAGE.read_text("utf-8"),
            app_call,
        )
