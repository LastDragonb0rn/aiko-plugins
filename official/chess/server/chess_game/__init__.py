"""Chess with her, by voice or on a 3D board.

The person says a move; the model passes it to `chess_move` in whatever
notation it heard (`e4`, `Nf3`, `e2e4`, `O-O`), the engine checks it, plays
hers, and hands back the board so she can talk about the game. One game at
a time, kept in memory. A "Chess" tile shows whose move it is.

Her moves are her own (roadmap 6.5.5, owner 2026-12-19: "she must play,
think and lead a strategy"): her model picks each one through
`ctx.choose_move` (SDK 1.23) from the board as she sees it, and keeps a short
plan from move to move. A language model cannot count exchanges and gave its
pieces away (owner, 2026-12-23), so the engine first leaves out the moves that
lose something and she chooses among the rest. The engine moves for her only when her brain is out (limit, error, no answer in time) or on an older
Core, and the board says so.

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
import re
from pathlib import Path

from aiko.sdk import PluginContext, Sensor
from pipecat.services.llm_service import FunctionCallParams

from .engine import Board, best_move, sound_moves, square, white_share

PAGE = Path(__file__).with_name("board.html")

_state: dict = {
    "board": None,
    "her_white": False,
    "level": "normal",
    "result": "",
    "moves": [],
    "plan": "",
    "told": None,  # her chance to win, in percent, when she last said something about the game
    "silent": 0,  # the person's moves since then
}
# The bar's last answer: (position, white's share), so a poll does not search again.
_share: dict = {"key": None, "value": 50}
_ctx: PluginContext | None = None
_rng = random.Random()


def _position_key(board: Board) -> tuple:
    return (tuple(board.squares), board.white_to_move, board.castling, board.en_passant)


def share_of(board: Board) -> int:
    """White's chance of winning now (0-100), searched once per position."""
    if _state["result"].startswith("she won (the person resigned)"):
        return 100 if _state["her_white"] else 0
    key = _position_key(board)
    if _share["key"] != key:
        _share.update(key=key, value=white_share(board))
    return _share["value"]


def standing(board: Board) -> str:
    """The bar in words, for her: whose chances and how much."""
    white = share_of(board)
    her = white if _state["her_white"] else 100 - white
    return f"your chances {her}%, the person's {100 - her}%"


# Material as players count it: a pawn 1, a knight or a bishop 3, a rook 5, a queen 9.
POINTS = {"P": 1, "N": 3, "B": 3, "R": 5, "Q": 9, "K": 0}
COUNTED = (("Q", "queen", "queens"), ("R", "rook", "rooks"), ("B", "bishop", "bishops"),
           ("N", "knight", "knights"), ("P", "pawn", "pawns"))


def material(board: Board, white: bool) -> tuple[str, int]:
    """One side's pieces in words ("king, queen, 2 rooks, 7 pawns") and their points."""
    have = [p.upper() for p in board.squares if p and p.isupper() == white]
    words = ["king"]
    for letter, one, many in COUNTED:
        n = have.count(letter)
        if n:
            words.append(one if n == 1 else f"{n} {many}")
    return ", ".join(words), sum(POINTS[p] for p in have)


def situation(board: Board | None = None) -> str:
    """The game in plain words from her side, no squares: what she answers "how am I doing?" from."""
    board = board if board is not None else _state["board"]
    if board is None:
        return "No game of chess is going on."
    her_white = _state["her_white"]
    mine, my_points = material(board, her_white)
    theirs, their_points = material(board, not her_white)
    parts = [
        f"You play {'white' if her_white else 'black'}, the person plays {'black' if her_white else 'white'}.",
        f"Your pieces: {mine} ({my_points} points of material).",
        f"The person's pieces: {theirs} ({their_points} points).",
    ]
    gap = my_points - their_points
    if gap == 0:
        parts.append("Material is even.")
    else:
        who = "You are" if gap > 0 else "The person is"
        parts.append(f"{who} ahead by {abs(gap)} point{'s' if abs(gap) != 1 else ''} of material.")
    result = _state["result"]
    if result:
        parts.append(f"The game is over: {result_for_her()}.")
        return " ".join(parts)
    parts.append(f"The bar: {standing(board)}.")
    hers = board.white_to_move == her_white
    parts.append("Your move." if hers else "The person's move.")
    if board.in_check():
        parts.append("You are in check." if hers else "The person is in check.")
    return " ".join(parts)


# Why a game was drawn, as she hears it, by the engine's word for it.
DRAW_FOR_HER = {
    "stalemate": "a draw by stalemate: the side to move has no legal move, but its king is not in check, so it is not checkmate",
    "draw": "a draw: neither side has enough pieces left to checkmate",
}


def draw_kind(board: Board | None) -> str:
    """Why the finished game is a draw: "stalemate", "material", or "" for any other end."""
    if board is None or _state["result"] != "draw":
        return ""
    return {"stalemate": "stalemate", "draw": "material"}.get(board.outcome(), "")


def result_for_her() -> str:
    """How the game ended in words, from her side; a draw always says why."""
    result, board = _state["result"], _state["board"]
    if result == "draw" and board is not None:
        return DRAW_FOR_HER.get(board.outcome(), result)
    return RESULT_FOR_HER.get(result, result)


def _summary(board: Board) -> dict:
    her_white = _state["her_white"]
    return {
        "board": board.text(white_bottom=not her_white),
        "board_note": "upper case = white, lower case = black, '.' = empty",
        # "You" is her in everything she reads here (her own side said as
        # «чёрные ответили» once the keys mixed "you" and "she").
        "you_play": "white" if her_white else "black",
        "the_person_plays": "black" if her_white else "white",
        "moves": " ".join(board.history[-12:]),
        "check": board.in_check(),
        "result": result_for_her() if _state["result"] == "draw" else _state["result"],
        # The same numbers as the bar beside the board (white's chance of winning).
        "standing": standing(board),
        # Where the game stands in words: answer "how am I doing?" only from this.
        "situation": situation(board),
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
        _state["result"] = (
            "she won" if winner_white == _state["her_white"] else "the person won"
        )
    elif outcome:
        _state["result"] = "draw"
    _save_game()
    _record_result("Chess")


# How hard she tries, as she is told it; the level never switches to the engine.
LEVEL_FOR_HER = {
    "easy": "easy: play casually, the way a friendly beginner would",
    "normal": "normal: play sensibly, like a decent club player",
    "hard": "hard: play your very best",
}


def _plain(san: str) -> str:
    return san.rstrip("+#")


def position_for_her(board: Board) -> str:
    """The board as she sees it from her side, and what a player there knows."""
    her_white = _state["her_white"]
    lines = [
        f"You play {'white' if her_white else 'black'}, the person plays {'black' if her_white else 'white'}.",
        "The board, your side at the bottom (upper case = white, lower case = black, '.' = empty):",
        board.text(white_bottom=her_white),
        "Moves so far: " + (" ".join(board.history[-24:]) or "none"),
    ]
    if board.in_check():
        lines.append("You are in check.")
    if _settings["bar"]:
        lines.append(f"The bar beside the board says: {standing(board)}.")
    return "\n".join(lines)


def _what_it_does(board: Board, move) -> str:
    """A move in a few words, so she need not read it off the board: what it takes, a check, castling."""
    facts = []
    took = _taken(board, move)
    if took:
        facts.append(f"takes a {PIECE_NAMES[took.upper()]}")
    if board.squares[move.start].upper() == "K" and abs(move.end - move.start) == 2:
        facts.append("castles")
    if move.promotion:
        facts.append(f"becomes a {PIECE_NAMES[move.promotion]}")
    san = board.san(move)
    if san.endswith("#"):
        facts.append("checkmate")
    elif san.endswith("+"):
        facts.append("check")
    return f"{_plain(san)} ({', '.join(facts)})" if facts else _plain(san)


def _her_last() -> str:
    """Her last move as `g1f3`, or ''."""
    return next((m["uci"] for m in reversed(_state["moves"]) if m["by"] != "you"), "")


def _offer(board: Board) -> tuple[str, dict]:
    """What she chooses from: the position in words and the sound moves by name."""
    moves = [m for m, _ in sound_moves(board, _state["level"], _her_last())]
    words = (
        "Only the moves that lose nothing are listed, the strongest first; choose the one "
        "that takes your plan a step further: " + ", ".join(_what_it_does(board, m) for m in moves) + "."
    )
    return f"{position_for_her(board)}\n{words}", {_plain(board.san(m)): m for m in moves}


async def _choose(board: Board):
    """Her move and whether the engine made it: her model first, the engine when she cannot."""
    ask = getattr(_ctx, "choose_move", None) if _ctx is not None else None
    if ask is not None:
        position, by_name = await asyncio.to_thread(_offer, board)
        try:
            answer = await ask(
                "chess",
                position,
                list(by_name),
                plan=_state["plan"],
                difficulty=LEVEL_FOR_HER[_state["level"]],
            )
        except Exception:  # noqa: BLE001 - an older Core, no permission, her brain away
            answer = None
        if answer and _plain(str(answer.get("move", ""))) in by_name:
            _state["plan"] = str(answer.get("plan") or _state["plan"])[:300]
            return by_name[_plain(str(answer["move"]))], False
    return await asyncio.to_thread(best_move, board, _state["level"], _rng, _her_last()), True


async def _her_turn(board: Board) -> str:
    """Her move, if it is hers; dropped when the game changed while she thought."""
    if _state["result"] or board.white_to_move != _state["her_white"]:
        return ""
    chosen, by_engine = await _choose(board)
    if (
        _gone
        or _state["board"] is not board
        or _state["result"]
        or board.white_to_move != _state["her_white"]
    ):
        return ""
    took = _taken(board, chosen)
    played = board.play(chosen)
    entry = _entry(chosen.uci, played, "her", took)
    if by_engine:
        entry["engine"] = True
    _state["moves"].append(entry)
    _finish(board)
    return played


def _start(board: Board, person_plays: str, level: str) -> None:
    _state.update(
        board=board,
        her_white=person_plays.lower() == "black",
        result="",
        moves=[],
        plan="",
        told=None,
        silent=0,
    )
    _state["level"] = level if level in ("easy", "normal", "hard") else "normal"
    _save_game()


async def _score_words() -> str:
    """The owner's score against her in Chess (SDK 1.26), for her at a game's start; "" with none."""
    ask = getattr(_ctx, "game_score", None) if _ctx is not None else None
    if ask is None:
        return ""
    try:
        got = await ask("Chess")
    except Exception:  # noqa: BLE001 - an older Core or no permission: no score
        return ""
    owner, her, draws = (int(got.get(k) or 0) for k in ("owner", "her", "draws"))
    if not owner + her + draws:
        return ""
    words = f"Your score in Chess against the owner: you won {her}, they won {owner}"
    return words + (f", draws: {draws}." if draws else ".")


async def new_game(person_plays: str = "white", level: str = "normal") -> dict:
    """Start a game; returns her first move when she has white."""
    board = Board.start()
    _start(board, person_plays, level)
    her = await _her_turn(board)
    score = await _score_words()
    return {
        **_summary(board),
        "your_move": her,
        **_mine(),
        **_words(_state["moves"][-1:]),
        **({"score": score} if score else {}),
    }


# Notation in her plan: "Nc6, then Nf6" read out as the move she just made
# ("Мой ход: конь на f6" after she played Nc6, aisuka D177).
_NOTATION = re.compile(r"\b(?:O-O(?:-O)?|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?[+#]?)(?=\W|$)")
# Asked on every move she is told about: once, the person's spoken move was
# talked about and never played (aisuka D177).
NEXT_MOVE = (
    "When the person says their next move, call chess_move with it at once, "
    "before saying anything about it."
)


def _spoken(match: re.Match) -> str:
    token = match.group(0)
    if token.startswith("O-O"):
        return "castling"
    return f"the {PIECE_NAMES[token[0]]}" if token[0] in "KQRBN" else "a pawn"


def plan_for_voice(plan: str) -> str:
    """Her plan with every move in notation said as its piece, for her reply."""
    return _NOTATION.sub(_spoken, plan)


def _mine() -> dict:
    """Her plan and whether the engine had to move for her, for her own reply."""
    last = next((m for m in reversed(_state["moves"]) if m["by"] == "her"), None)
    plan = plan_for_voice(_state["plan"]) if _state["plan"] else ""
    out = {"your_plan": plan} if plan else {}
    if last and last.get("engine"):
        out["engine_moved"] = (
            "your brain did not answer in time, so the engine moved for you"
        )
    return out


def why_not(board: Board, text: str) -> str:
    """Why the person's move cannot be played, in pieces, when it is plain.

    Asked for «ферзь на f3» with the person's own knight there, she said
    «там моя пешка на e4 и слон» (aisuka D177): the reason she guesses is
    often wrong, so the board says it.
    """
    found = re.search(r"([a-h][1-8])\W*$", text.strip().lower())
    if not found:
        return ""
    target = square(found.group(1))
    piece = board.squares[target]
    mine = board.white_to_move
    if piece and piece.isupper() == mine:
        return f"the person's own {PIECE_NAMES[piece.upper()]} already stands there"
    kind = text.strip()[0]
    if kind in "KQRBN":
        if not any(
            m.end == target and board.squares[m.start].upper() == kind for m in board.legal_moves()
        ):
            return f"the person's {PIECE_NAMES[kind]} cannot go there now"
    return ""


def person_move(text: str) -> dict:
    """The person's move alone: checked and played, or an error with the legal moves."""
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
        why = why_not(board, text)
        return {
            **({"why": why} if why else {}),
            "error": f"not a legal move: {text}",
            "legal_moves": " ".join(legal),
            **_summary(board),
        }
    took = _taken(board, chosen)
    yours = board.play(chosen)
    _state["moves"].append(_entry(chosen.uci, yours, "you", took))
    _finish(board)
    return {"person_move": yours}


async def move(text: str) -> dict:
    """The person's move, then hers, chosen by her own model."""
    before = len(_state["moves"])
    done = person_move(text)
    if "error" in done:
        return done
    board = _state["board"]
    her = await _her_turn(board)
    done = {**done, "your_move": her, **_mine(), **_summary(board)}
    return {**done, **_words(_state["moves"][before:])}


def _words(moves: list[dict]) -> dict:
    """The moves just played, told in pieces from her side, and the ask not to name squares."""
    words = {"note": NO_SQUARES + NO_GENDER + " " + NEXT_MOVE}
    for m in moves:
        words["your_move_words" if m["by"] == "her" else "person_move_words"] = move_words(
            m
        )
    return words


def board_state() -> dict:
    """What the 3D board shows: every square, whose move, the moves and who made them."""
    board: Board | None = _state["board"]
    if board is None:
        board = Board.start()
        _start(board, "white", _state["level"])
    person_moves = board.white_to_move != _state["her_white"] and not _state["result"]
    return {
        "squares": list(board.squares),
        "her_white": _state["her_white"],
        "white_to_move": board.white_to_move,
        "moves": list(_state["moves"]),
        "legal": sorted(m.uci for m in board.legal_moves()) if person_moves else [],
        "result": _state["result"],
        "draw": draw_kind(board),
        "check": board.in_check() and not _state["result"],
        "walk": _settings["walk"],
        "sound": _settings["sound"],
        "bar": _settings["bar"],
        "white_share": share_of(board) if _settings["bar"] else None,
    }


# She does not comment on every move (owner, 2026-12-28): after a remark she
# lets this many of the person's moves pass, then speaks of an ordinary one
# this often. What matters (`_worth_a_word`) needs only a move of rest, and the
# end of the game none.
QUIET_MOVES = 4
REST_MOVES = 2
CHAT_CHANCE = 0.35
# Seconds the board takes to show the moves with walking on, so she speaks
# about a move once it has been seen.
SHOW_S = {True: 5.0, False: 1.5}
# How long her reply takes to be heard: news she speaks of is told this
# much earlier, so her line lands with the move, not 6-8 s after it (D166/D167).
LEAD_S = 3.0
# The remark itself. Her plan is hers to know; reciting it with every move is not a talk.
REMARK_ASK = (
    " React the way you would at a real board, in your own character, in one short line."
    " Do not retell the move and do not explain your plan."
)


def news_delay(*, walk: bool, speak: bool) -> float:
    """How long to wait before telling her of the moves: the board shows them first."""
    show = SHOW_S[walk]
    return max(0.0, show - LEAD_S) if speak else show


_settings: dict = {"walk": True, "sound": True, "bar": True}
# A swing of the bar this big (points of white's share) in one exchange is worth a word.
SWING = 25
_telling: set = set()  # news on its way to her, kept alive until sent
# A plugin reload (an update, or installing any other plugin) builds this module
# afresh and reads the game back, but nobody restarts her move, so a game left on
# her turn hung on "Thinking…" (D174b). The first board request after a load
# restarts it once.
_resumed = False
# Set when this copy is going away (update/reload/off). A cancellation on unload
# can be swallowed in the model's HTTP call, so the going-away copy also checks
# this after it has its move and bails before touching the board or the disk, so
# two copies can never both play (D174b / CH27).
_gone = False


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


def _game_file():
    folder = getattr(_ctx, "data_dir", None) if _ctx is not None else None
    return Path(folder) / "game.json" if isinstance(folder, (str, Path)) else None


def _save_game() -> None:
    """Keep the game on disk, so a plugin update or a Core restart goes on with it (M329)."""
    path = _game_file()
    if path is None:
        return
    board: Board | None = _state["board"]
    data = {k: v for k, v in _state.items() if k != "board"}
    if board is not None:
        data["board"] = {
            "squares": board.squares,
            "white_to_move": board.white_to_move,
            "castling": board.castling,
            "en_passant": board.en_passant,
            "history": board.history,
        }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    except (OSError, TypeError):
        pass


def _load_game() -> None:
    # A plain plugin reload re-runs register() in the SAME module, so the live
    # game is already in memory and a move may be on its way. Keep it: replacing
    # the board would strand that in-flight move, leaving the board on "Thinking…"
    # for good (D174b).
    if _state["board"] is not None:
        return
    path = _game_file()
    try:
        if path is None or not path.exists():
            return
        data = json.loads(path.read_text("utf-8"))
        raw = data.pop("board", None)
        board = None
        if isinstance(raw, dict) and len(raw.get("squares", [])) == 64:
            board = Board(
                [str(x) for x in raw["squares"]],
                bool(raw.get("white_to_move", True)),
                str(raw.get("castling", "")),
                int(raw.get("en_passant", -1)),
                [str(x) for x in raw.get("history", [])],
            )
        _state.update({k: v for k, v in data.items() if k in _state})
        _state["board"] = board
    except (OSError, ValueError, TypeError, KeyError):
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
RESULT_FOR_HER = {
    "she won": "you won",
    "she won (the person resigned)": "you won, the person resigned",
}


# Live checks 2026-12-23: «ты двинула ладью», «что ты задумала» to a person nobody had told
# her about; a rule without examples did not help. «Твоя ферзь» is from the same games.
# No example of what not to say: «ты сдалась», «что ты задумала» came back 5 times
# in 10 lines while the ask forbade them by name (live check 2026-12-29).
NO_GENDER = (
    " Speak to the person as «you», never about them. Unless you know whether they are a man or a woman, let no word"
    " show it: in Russian and Ukrainian use only the present or the future tense about them («ходишь», «берёшь»,"
    " «сдаёшься»), and the past tense only about a piece; «ферзь» is masculine."
)


def move_words(m: dict) -> str:
    """One move in words, from her side of the board: "You" is her, and every
    piece says whose it is. No squares (NZ, 2026-12-18: "I took her knight,
    she thinks I gave my knight away"; "she must not say coordinates")."""
    hers = m["by"] != "you"
    who, own, other = (
        ("You", "your", "the person's") if hers else ("The person", "their", "your")
    )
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


def _worth_a_word(moves: list[dict], swing: tuple[int, int] | None) -> bool:
    """A new queen, a queen taken, or a game that has turned.

    A pawn or a piece exchanged, or a check, is an ordinary move.
    """
    return (
        bool(swing and abs(swing[1] - swing[0]) >= SWING)
        or any((m.get("took") or "").upper() == "Q" or "=" in m["san"] for m in moves)
    )


def board_news(
    moves: list[dict],
    result: str,
    rng: random.Random = _rng,
    swing: tuple[int, int] | None = None,
    plan: str = "",
    now: str = "",
    why: str = "",
    silent: int = QUIET_MOVES,
) -> tuple[str, bool]:
    """What she is told about the latest moves, and whether to answer out loud.

    `swing` is her chance on the "who is winning" bar when she last spoke and
    now, in percent; `silent` how many of the person's moves passed since then.
    """
    lines = [move_words(m) for m in moves]
    if swing and not result:
        before, after = swing
        if abs(after - before) >= SWING:
            turn = "for you" if after > before else "against you"
            lines.append(
                f"The game turned {turn}: your chances went from {before}% to {after}%."
            )
    if result:
        lines.append(f"The game is over: {why or RESULT_FOR_HER.get(result, result)}.")
    if plan and not result:
        lines.append(f"Your plan, as you chose your move: {plan}")
    if now:
        # Every line she hears carries where the game stands, so she never guesses the material.
        lines.append(f"Now: {now}")
    speak = (
        bool(result)
        or (silent >= REST_MOVES and _worth_a_word(moves, swing))
        or (silent >= QUIET_MOVES and rng.random() < CHAT_CHANCE)
    )
    ask = REMARK_ASK if speak else " Just keep it in mind; no need to answer."
    return "On the 3D chess board: " + " ".join(lines) + ask + " " + NO_SQUARES + NO_GENDER, speak


PIECE_NAMES = {
    "P": "pawn",
    "N": "knight",
    "B": "bishop",
    "R": "rook",
    "Q": "queen",
    "K": "king",
}


def _her_name(request: dict) -> str:
    """The active character's name, as Core tells it with the owner's calls (SDK 1.20); '' before that."""
    companion = (request.get("from") or {}).get("companion") or {}
    return str(companion.get("name") or "")


async def app_call(request: dict) -> dict:
    """The board's requests: {"op": "state" | "move" | "new" | "settings", ...}."""
    return {**await _answer(request), "her_name": _her_name(request)}


async def _answer(request: dict) -> dict:
    op = request.get("op")
    global _resumed
    if not _resumed:
        _resumed = True
        # After a reload: if the loaded game waits on her and no move is already
        # on its way, play it once (D174b). Ops that start their own move (new,
        # move, resign) need no nudge.
        board = _state["board"]
        if (
            op not in ("new", "move", "resign")
            and board is not None
            and not _state["result"]
            and board.white_to_move == _state["her_white"]
            and not _telling
        ):
            _later(_answer_on_board(board, len(_state["moves"]), _her_share(board)))
    if op == "settings":
        for key in ("walk", "sound", "bar"):
            if isinstance(request.get(key), bool):
                _settings[key] = request[key]
                _save_settings()
        return board_state()
    if op == "new":
        board = Board.start()
        _start(board, str(request.get("person_plays") or "white"), _state["level"])
        now_words = await asyncio.to_thread(situation, board)
        score = await _score_words()
        await _tell_her(
            "The person started a new chess game with you on the 3D board. "
            + (f"{score} " if score else "")
            + f"Now: {now_words} Say something short to start."
            + NO_GENDER
        )
        # She thinks over her first move while the board shows "Thinking…" (a poll picks it up).
        _later(_answer_on_board(board, 0, None))
        return board_state()
    if op == "resign":
        if resign():
            _later(
                _tell_her(
                    "On the 3D chess board: " + resigned_words()
                    + RESIGN_ASK
                    + NO_GENDER
                )
            )
        return board_state()
    if op == "move":
        uci = str(request.get("uci") or "")
        before = len(_state["moves"])
        board = _state["board"]
        was = await asyncio.to_thread(_her_share, board) if board is not None else None
        done = person_move(uci)
        if "error" in done:
            return {**board_state(), "error": done["error"]}
        _later(_answer_on_board(_state["board"], before, was))
        return board_state()
    return board_state()


def _later(coro) -> None:
    """Run in the background, kept alive until done (`settled()` waits for it)."""
    task = asyncio.get_running_loop().create_task(coro)
    _telling.add(task)
    task.add_done_callback(_telling.discard)


async def settled() -> None:
    """Wait until her move and what she is told about it are done (for tests)."""
    while _telling:
        await asyncio.gather(*list(_telling), return_exceptions=True)


def _on_unload() -> None:
    """This copy is going away (updated, reloaded or turned off): stop its
    in-flight move so an old copy cannot write a move the live copy never made.

    On an update the new copy loads in a fresh module while this one's move is
    still being thought out; left running it would reach the board and the disk
    on its own and could diverge from the new copy (D174b). Cancelling it here
    keeps one copy in charge.
    """
    global _gone
    _gone = True
    for task in list(_telling):
        task.cancel()
    _telling.clear()

# How a finished game ends for her, by the result line.
HER_OUTCOME = {
    "she won": "win",
    "she won (the person resigned)": "win",
    "the person won": "loss",
    "draw": "draw",
}


def _record_result(name: str) -> None:
    """Keep who won for the players' ratings (SDK 1.25), in the background.

    An older Core, a missing permission or no running loop leave the game
    as it is: a rating is never worth breaking the game.
    """
    hers = HER_OUTCOME.get(_state["result"])
    record = getattr(_ctx, "record_game", None) if _ctx is not None else None
    if hers is None or record is None:
        return
    theirs = {"win": "loss", "loss": "win"}.get(hers, hers)
    players = [
        {"name": "", "role": "owner", "outcome": theirs},
        {"name": "", "role": "her", "outcome": hers},
    ]

    async def send() -> None:
        try:
            await record(name, players)
        except Exception:  # noqa: BLE001 - see above
            pass

    try:
        _later(send())
    except RuntimeError:
        pass



async def _answer_on_board(board: Board, before: int, was: int | None) -> None:
    """Her move on the board, then the news of both moves, once the board has shown them."""
    await _her_turn(board)
    if _gone:
        # This copy is going away: _her_turn made no move, so saving now would
        # write a board without her move (fewer moves than the live copy) and
        # tell her about a move that never happened (D174b / CH27).
        return
    if _state["board"] is not board or _state["result"] == RESIGNED:
        return  # another game, or one resigned while she thought: she knows of that already
    now = await asyncio.to_thread(_her_share, board)
    before_now = _state["told"] if _state["told"] is not None else was
    swing = (before_now, now) if before_now is not None else None
    moves = _state["moves"][before:]
    if not moves:
        return
    _state["silent"] += sum(m["by"] == "you" for m in moves)
    hers = any(m["by"] == "her" and not m.get("engine") for m in moves)
    now_words = await asyncio.to_thread(situation, board)
    text, speak = board_news(
        moves,
        _state["result"],
        swing=swing,
        plan=_state["plan"] if hers else "",
        now=now_words,
        why=result_for_her() if _state["result"] else "",
        silent=_state["silent"],
    )
    if speak or _state["told"] is None:
        _state["told"] = now
    if speak:
        _state["silent"] = 0
    _save_game()
    await _tell_her(text, speak=speak, delay_s=news_delay(walk=bool(_settings["walk"]), speak=speak))


def _her_share(board: Board) -> int:
    white = share_of(board)
    return white if _state["her_white"] else 100 - white


class BoardWatch(Sensor):
    """Keeps the plugin able to tell her about board moves while a conversation runs."""

    name = "chess board"

    async def run(self, ctx: PluginContext) -> None:
        await asyncio.Event().wait()


async def chess_new_game(
    params: FunctionCallParams,
    person_plays: str = "white",
    level: str = "normal",
    first_move: str = "",
):
    """Start a new game of chess with the person; any game in progress is dropped.

    Args:
        person_plays: "white" or "black", the side the person takes.
        level: "easy", "normal" or "hard": how well you play.
        first_move: The person's first move when they already said it while
            asking for the game («давай в шахматы, е2 на е4» -> "e4"); it is
            played at once and you answer it. Leave empty otherwise.
    """
    started = await new_game(person_plays, level)
    if first_move.strip() and person_plays.strip().lower() != "black":
        # «…мой ход: пешка е два на е четыре» started a game and the move
        # was never played (aisuka D177, after #18).
        started = await move(first_move)
    await params.result_callback(started)


async def chess_move(params: FunctionCallParams, move_text: str):
    """Play the person's chess move, then make hers; returns both and the board.

    Everything it returns says "you" for you: `your_move` and
    `your_move_words` are your own move, `person_move` and
    `person_move_words` the person's. Say what happened in pieces, in the
    first person ("I took your knight with my bishop"); never name a square
    or use chess notation out loud. You chose your move yourself:
    `your_plan` is the plan you chose it by: keep it to yourself unless
    asked, and say your move in a few words. Call it every time the person names a move, before you say
    anything about that move; your own move is only the one it returns.

    Args:
        move_text: The person's move in algebraic notation, e.g. "e4", "Nf3", "exd5", "O-O", "e7e8q". Pieces are K Q R B N in English letters.
    """
    await params.result_callback(await move(move_text))


async def chess_board(params: FunctionCallParams):
    """Show the current chess game: the board, the recent moves, the result if over."""
    board = _state["board"]
    await params.result_callback(
        _summary(board) if board else {"error": "no game in progress"}
    )


async def chess_situation(params: FunctionCallParams):
    """How the chess game stands: the pieces and material on each side, who is ahead, the bar's chances, whose move.

    Call it whenever the person asks how the game is going, what pieces are
    left, or who is winning; answer only from what it returns, and never
    name a square.
    """
    await params.result_callback({"situation": await asyncio.to_thread(situation)})


# «Партия есть партия, спасибо за игру» named no winner, and «твой конь дрался до
# конца» was made up: that knight was long gone (live check 2026-12-29).
# «They resigned» came back in the past tense, «сдался» or «сдалась» by chance, 5 of 6 times.
RESIGN_ASK = (
    " Say in your own character, in one short line and without gloating, that they give up and the game is yours."
    " In Russian and Ukrainian say it in the present tense: «сдаёшься», «партия моя»."
    " Say nothing about pieces or moves."
)
RESIGNED = "she won (the person resigned)"


def resigned_words() -> str:
    """Who gave up, told so that she cannot take her own colour for the person's."""
    hers, theirs = ("white", "black") if _state["her_white"] else ("black", "white")
    return f"The person, who plays {theirs}, gives up the game now. You play {hers} and win."


def resign() -> bool:
    """The person gives up the game, by voice or on the board; False when there is none to give up."""
    if _state["board"] is None or _state["result"]:
        return False
    _state["result"] = RESIGNED
    _save_game()
    _record_result("Chess")
    return True


async def chess_resign(params: FunctionCallParams):
    """The person resigns the chess game."""
    if not resign():
        await params.result_callback({"error": "no game in progress"})
        return
    note = resigned_words() + RESIGN_ASK
    await params.result_callback({**_summary(_state["board"]), "result": "you won, the person resigned", "note": note})


# The tile in the app's languages; an older Core shows the English (D311).
_TILE_WORDS = {
    "en": {"hers": "opponent's move", "yours": "your move", "won": "you won", "lost": "you lost", "draw": "draw"},
    "uk": {"hers": "хід суперника", "yours": "ваш хід", "won": "ви перемогли", "lost": "ви програли", "draw": "нічия"},
    "ru": {"hers": "ход соперника", "yours": "ваш ход", "won": "вы победили", "lost": "вы проиграли", "draw": "ничья"},
    "es": {"hers": "mueve el rival", "yours": "le toca a usted", "won": "ha ganado usted", "lost": "ha perdido usted", "draw": "tablas"},
    "ja": {"hers": "相手の番", "yours": "あなたの番", "won": "あなたの勝ち", "lost": "あなたの負け", "draw": "引き分け"},
}


def _tile_key(board) -> str:
    """Where the game stands, as a key of `_TILE_WORDS`."""
    result = _state["result"]
    if result:
        return "lost" if result.startswith("she won") else "draw" if result == "draw" else "won"
    return "hers" if board.white_to_move == _state["her_white"] else "yours"


async def chess_tile() -> dict:
    """The "Chess" tile: whose move, and the last moves."""
    board = _state["board"]
    if board is None:
        return {"value": "—", "caption": ""}
    key, moves = _tile_key(board), " ".join(board.history[-6:])
    words = {language: {"value": said[key]} for language, said in _TILE_WORDS.items()}
    return {**words["en"], "caption": moves, "words": words}


# The page's buttons she may point at, each marked `data-aiko` in page/index.html.
PLACES = {
    "new_white": {
        "en": "New game as white",
        "uk": "Нова партія білими",
        "ru": "Новая партия белыми",
        "es": "Nueva partida con blancas",
        "ja": "白で新しいゲーム",
    },
    "new_black": {
        "en": "New game as black",
        "uk": "Нова партія чорними",
        "ru": "Новая партия чёрными",
        "es": "Nueva partida con negras",
        "ja": "黒で新しいゲーム",
    },
    "resign": {"en": "Resign", "uk": "Здатися", "ru": "Сдаться", "es": "Rendirse", "ja": "投了"},
    "sound": {"en": "Sound", "uk": "Звук", "ru": "Звук", "es": "Sonido", "ja": "サウンド"},
    "animations": {"en": "Animations", "uk": "Анімації", "ru": "Анимации", "es": "Animaciones", "ja": "アニメーション"},
    "win_bar": {"en": "Who is winning", "uk": "Хто виграє", "ru": "Кто выигрывает", "es": "Quién va ganando", "ja": "形勢表示"},
}


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx, _resumed, _gone
    _ctx = ctx
    # On a plain reload the module kept _resumed True from last time; clear it so
    # the first poll after the reload re-kicks her move if one is owed (D174b).
    _resumed = False
    _gone = False
    ctx.on_unload(_on_unload)
    _load_settings()
    _load_game()
    ctx.add_tool(chess_new_game)
    ctx.add_tool(chess_move)
    ctx.add_tool(chess_board)
    ctx.add_tool(chess_resign)
    ctx.add_tool(chess_situation)
    ctx.add_widget("game", {"en": "Chess", "uk": "Шахи", "ru": "Шахматы", "es": "Ajedrez", "ja": "チェス"}, chess_tile)
    ctx.add_sensor(BoardWatch())
    if PAGE.exists():
        title = {"en": "Chess", "uk": "Шахи", "ru": "Шахматы", "es": "Ajedrez", "ja": "チェス"}
        page = PAGE.read_text("utf-8")
        try:
            # SDK 1.16: spots of the page she may point at ("where do I start a new game?").
            ctx.add_app("board", title, page, app_call, places=PLACES)
        except TypeError:
            ctx.add_app("board", title, page, app_call)
