"""Draughts with her, by voice or on a 3D board.

The person says a move; the model passes it to `checkers_move` as it heard
it (`c3-d4`, `c3 d4`, `c3:e5:g3`), the engine checks it, plays hers, and
hands back the board so she can talk about the game. One game at a time,
kept in memory. A "Checkers" tile shows whose move it is.

Her moves are her own (roadmap 6.5.5, owner 2026-12-19: "she must play,
think and lead a strategy"): her model picks each one through
`ctx.choose_move` (SDK 1.23) from the board as she sees it, and keeps a short
plan from move to move. A language model cannot count captures and gave its
pieces away (owner, 2026-12-28), so the search first leaves out the moves that
lose something and she chooses among the rest. The engine moves for her
only when her brain is out (limit, error, no answer in time) or on an older
Core, and the board says so.

The "Checkers" app shows the same game on a 3D board inside the Aiko app,
where two little players push the pieces across the board like sledges:
the page is `board.html`, built from `official/checkers/page`. A move made
on the board is told to her so she can
talk about it, and she does so now and then, not after every move.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import random
from pathlib import Path

from aiko.sdk import PluginContext, Sensor
from pipecat.services.llm_service import FunctionCallParams

from .engine import Board, name_of
from .search import best_move, sound_moves

PAGE = Path(__file__).with_name("board.html")

_state: dict = {
    "board": None,
    "her_white": False,
    "level": "normal",
    "result": "",
    "moves": [],
    "plan": "",
    "plan_fits": False,  # whether her last move was chosen by the plan, not the only one there was
    "score": 0,  # how she stands by the search after her last move, a man being 100
    "told": 0,  # that score when she last said something about the game
    "silent": 0,  # the person's moves since then
}
_ctx: PluginContext | None = None
_rng = random.Random()


def _side_count(left: dict, white: bool) -> tuple[int, int]:
    """Pieces and kings of one colour."""
    men, kings = ("w", "W") if white else ("b", "B")
    return left[men] + left[kings], left[kings]


def _plural(n: int) -> str:
    return f"{n} piece" + ("" if n == 1 else "s")


def _pieces(n: int, kings: int) -> str:
    word = "piece" if n == 1 else "pieces"
    crowned = "no kings" if not kings else "1 king" if kings == 1 else f"{kings} kings"
    return f"{n} {word} ({crowned})"


def situation(board: Board | None = None) -> str:
    """The game in plain words from her side: what she answers "how am I doing?" from."""
    board = board if board is not None else _state["board"]
    if board is None:
        return "No game of draughts is going on."
    her_white = _state["her_white"]
    left = board.count()
    mine, my_kings = _side_count(left, her_white)
    theirs, their_kings = _side_count(left, not her_white)
    parts = [
        f"You play {'white' if her_white else 'black'}, the person plays {'black' if her_white else 'white'}.",
        f"Your pieces: {_pieces(mine, my_kings)}. The person's pieces: {_pieces(theirs, their_kings)}.",
    ]
    result = _state["result"]
    if result:
        parts.append(f"The game is over: {RESULT_FOR_HER.get(result, result)}.")
        return " ".join(parts)
    # A king is worth about three men, as players count it.
    mine_worth, theirs_worth = mine + 2 * my_kings, theirs + 2 * their_kings
    kings_note = ", counting a king as three men" if my_kings or their_kings else ""
    if mine_worth == theirs_worth:
        parts.append(f"Material is even{kings_note}.")
    else:
        who = "You are" if mine_worth > theirs_worth else "The person is"
        gap = abs(mine_worth - theirs_worth)
        unit = "man" if gap == 1 else "men"
        parts.append(f"{who} ahead by {gap} {unit}{kings_note}." if kings_note else f"{who} ahead by {_plural(gap)}.")
    hers = board.white_to_move == her_white
    legal = board.legal_moves()
    parts.append("Your move." if hers else "The person's move.")
    if legal and legal[0].taken:
        parts.append(("You" if hers else "The person") + " must take.")
    return " ".join(parts)


# The end of a game as she hears it: "you" is her.
RESULT_FOR_HER = {
    "she won": "you won",
    "she won (the person resigned)": "you won, the person resigned",
    "the person won": "the person won",
    "draw": "a draw",
}


def _summary(board: Board) -> dict:
    her_white = _state["her_white"]
    left = board.count()
    return {
        "board": board.text(white_bottom=not her_white),
        "board_note": "w = white man, W = white king, b = black man, B = black king, '.' = empty",
        # "You" is her in everything she reads here (aisuka D166 live check).
        "you_play": "white" if her_white else "black",
        "the_person_plays": "black" if her_white else "white",
        "moves": " ".join(board.history[-12:]),
        "white_left": left["w"] + left["W"],
        "black_left": left["b"] + left["B"],
        "result": _state["result"],
        # Where the game stands in words: answer "how am I doing?" only from this.
        "situation": situation(board),
    }


def _entry(move, by: str) -> dict:
    """One move as the board shows it: the squares it stands on, what it took, a crowning."""
    entry = {"uci": move.text, "san": move.text, "by": by}
    if move.taken:
        entry["took"] = [name_of(sq) for sq in move.taken]
    if move.crowned:
        entry["crowned"] = True
    return entry


def _finish(board: Board) -> None:
    outcome = board.outcome()
    if outcome == "no moves":
        # The side to move has nothing left to play: the one who moved last won.
        winner_white = not board.white_to_move
        _state["result"] = "she won" if winner_white == _state["her_white"] else "the person won"
    elif outcome:
        _state["result"] = "draw"
    _save_game()
    _record_result("Checkers")


# How hard she tries, as she is told it; the level never switches to the engine.
LEVEL_FOR_HER = {
    "easy": "easy: play casually, the way a friendly beginner would",
    "normal": "normal: play sensibly, like a decent club player",
    "hard": "hard: play your very best",
}


def position_for_her(board: Board) -> str:
    """The board as she sees it from her side, and what a player there knows."""
    her_white = _state["her_white"]
    left = board.count()
    legal = board.legal_moves()
    lines = [
        "Draughts on 8x8 with flying kings: men move diagonally forward, take forward and backward, "
        "taking is compulsory and a chain goes on to the end; a man reaching the last row becomes "
        "a king, which flies along diagonals.",
        f"You play {'white' if her_white else 'black'}, the person plays {'black' if her_white else 'white'}.",
        "The board, your side at the bottom (w = white man, W = white king, b = black man, "
        "B = black king, '.' = empty):",
        board.text(white_bottom=her_white),
        f"Pieces left: white {left['w'] + left['W']}, black {left['b'] + left['B']}.",
        "Moves so far: " + (" ".join(board.history[-24:]) or "none"),
    ]
    if legal and legal[0].taken:
        lines.append("You must take.")
    return "\n".join(lines)


def _what_it_does(board: Board, move) -> str:
    """A move in a few words, so she need not count it out on the board."""
    facts = []
    if move.taken:
        facts.append("takes " + _plural(len(move.taken)))
    if move.crowned:
        facts.append("becomes a king")
    after = board.copy()
    after.apply(move)
    answers = after.legal_moves()
    if not answers:
        facts.append("wins the game")
    elif answers[0].taken:
        facts.append("the person must take, and you get it back")
    return f"{move.text} ({', '.join(facts)})" if facts else move.text


def _offer(board: Board) -> tuple[str, dict, dict]:
    """What she chooses from: the position in words, the sound moves by name, and their scores."""
    rated = sound_moves(board, _state["level"])
    words = (
        "Only the moves that give nothing away are listed, the strongest first; choose the one "
        "that takes your plan a step further: " + ", ".join(_what_it_does(board, m) for m, _ in rated) + "."
    )
    return (
        f"{position_for_her(board)}\n{words}",
        {m.text: m for m, _ in rated},
        {m.text: score for m, score in rated},
    )


async def _choose(board: Board):
    """Her move, whether the engine made it, and its score: her model first, the engine when she cannot."""
    ask = getattr(_ctx, "choose_move", None) if _ctx is not None else None
    position, by_name, scores = await asyncio.to_thread(_offer, board)
    if len(by_name) == 1:
        # Nothing to think over: she plays the only sound move at once.
        name = next(iter(by_name))
        _state["plan_fits"] = False
        return by_name[name], False, scores[name]
    if ask is not None:
        try:
            answer = await ask(
                "draughts",
                position,
                list(by_name),
                plan=_state["plan"],
                difficulty=LEVEL_FOR_HER[_state["level"]],
            )
        except Exception:  # noqa: BLE001 - an older Core, no permission, her brain away
            answer = None
        name = str(answer.get("move", "")) if answer else ""
        if name in by_name:
            _state["plan"] = str(answer.get("plan") or _state["plan"])[:300]
            _state["plan_fits"] = True
            return by_name[name], False, scores[name]
    chosen = await asyncio.to_thread(best_move, board, _state["level"], _rng)
    return chosen, True, scores.get(chosen.text, _state["score"])


async def _her_turn(board: Board) -> str:
    """Her move, if it is hers; dropped when the game changed while she thought."""
    if _state["result"] or board.white_to_move != _state["her_white"]:
        return ""
    chosen, by_engine, score = await _choose(board)
    if _gone or _state["board"] is not board or _state["result"] or board.white_to_move != _state["her_white"]:
        return ""
    played = board.play(chosen)
    entry = _entry(chosen, "her")
    if by_engine:
        entry["engine"] = True
    _state["moves"].append(entry)
    _state["score"] = score
    _finish(board)
    return played


def _start(board: Board, person_plays: str, level: str) -> None:
    _state.update(board=board, her_white=person_plays.lower() == "black", result="", moves=[], plan="")
    _state.update(score=0, told=0, silent=0)
    _state["level"] = level if level in ("easy", "normal", "hard") else "normal"
    _save_game()


def _mine() -> dict:
    """Her plan and whether the engine had to move for her, for her own reply."""
    last = next((m for m in reversed(_state["moves"]) if m["by"] == "her"), None)
    out = {"your_plan": _state["plan"]} if _state["plan"] and _state["plan_fits"] else {}
    if last and last.get("engine"):
        out["engine_moved"] = "your brain did not answer in time, so the engine moved for you"
    return out


async def _score_words() -> str:
    """The owner's score against her in Checkers (SDK 1.26), for her at a game's start; "" with none."""
    ask = getattr(_ctx, "game_score", None) if _ctx is not None else None
    if ask is None:
        return ""
    try:
        got = await ask("Checkers")
    except Exception:  # noqa: BLE001 - an older Core or no permission: no score
        return ""
    owner, her, draws = (int(got.get(k) or 0) for k in ("owner", "her", "draws"))
    if not owner + her + draws:
        return ""
    words = f"Your score in Checkers against the owner: you won {her}, they won {owner}"
    return words + (f", draws: {draws}." if draws else ".")


async def new_game(person_plays: str = "white", level: str = "normal") -> dict:
    """Start a game; returns her first move when she has white (white moves first)."""
    board = Board.start()
    _start(board, person_plays, level)
    her = await _her_turn(board)
    score = await _score_words()
    return {**_summary(board), "your_move": her, **_mine(), **({"score": score} if score else {})}


def person_move(text: str) -> dict:
    """The person's move alone: checked and played, or an error with the legal moves."""
    board: Board | None = _state["board"]
    if board is None:
        return {"error": "no game: start one with checkers_new_game"}
    if _state["result"]:
        return {"error": "the game is over", **_summary(board)}
    if board.white_to_move == _state["her_white"]:
        return {"error": "it is her move", **_summary(board)}
    chosen = board.parse(text)
    if chosen is None:
        legal = sorted(m.text for m in board.legal_moves())
        must = board.legal_moves()[0].taken if board.legal_moves() else ()
        return {
            "error": f"not a legal move: {text}" + (" (taking is compulsory)" if must else ""),
            "legal_moves": " ".join(legal),
            **_summary(board),
        }
    yours = board.play(chosen)
    _state["moves"].append(_entry(chosen, "you"))
    _finish(board)
    return {"person_move": yours}


async def move(text: str) -> dict:
    """The person's move, then hers, chosen by her own model."""
    done = person_move(text)
    if "error" in done:
        return done
    board = _state["board"]
    her = await _her_turn(board)
    return {**done, "your_move": her, **_mine(), **_summary(board)}


def board_state() -> dict:
    """What the 3D board shows: every square, whose move, the moves and who made them."""
    board: Board | None = _state["board"]
    if board is None:
        board = Board.start()
        _start(board, "white", _state["level"])
    person_moves = board.white_to_move != _state["her_white"] and not _state["result"]
    legal = board.legal_moves() if person_moves else []
    return {
        "squares": list(board.squares),
        "her_white": _state["her_white"],
        "white_to_move": board.white_to_move,
        "moves": list(_state["moves"]),
        "legal": sorted(m.text for m in legal),
        "must_take": bool(legal and legal[0].taken),
        "result": _state["result"],
        "walk": _settings["walk"],
        "sound": _settings["sound"],
        "bar": _settings["bar"],
    }


# She does not comment on every move (owner, 2026-12-28): after a remark she
# lets this many of the person's moves pass, then speaks of an ordinary one
# this often. What matters (`_worth_a_word`) needs only a move of rest, and the
# end of the game none.
QUIET_MOVES = 4
REST_MOVES = 2
CHAT_CHANCE = 0.35
# The game has turned: the score moved by nearly a man since she last spoke.
SWING = 80
# Past two men the game is decided: winning by more is no news.
DECIDED = 200
# Seconds the board takes to show the moves with animations on, so she speaks
# about a move once it has been seen.
SHOW_S = {True: 5.0, False: 1.5}
# How long her reply takes to be heard: news she speaks of is told this
# much earlier, so her line lands with the move, not 6-8 s after it (D166/D167).
LEAD_S = 3.0
# The remark itself. Her plan is hers to know; reciting it with every move is not a talk.
REMARK_ASK = (
    " React the way you would at a real board, in your own character, in one short line."
    " Do not retell the move, name no squares and do not explain your plan."
)


def news_delay(*, walk: bool, speak: bool) -> float:
    """How long to wait before telling her of the moves: the board shows them first."""
    show = SHOW_S[walk]
    return max(0.0, show - LEAD_S) if speak else show


_settings: dict = {"walk": True, "sound": True, "bar": True}
_telling: set = set()  # news on its way to her, kept alive until sent
# A plugin reload (an update, or installing any other plugin) builds this module
# afresh and reads the game back, but nobody restarts her move, so a game left on
# her turn hung on "Thinking…" (D174b). The first board request after a load
# restarts it once.
_resumed = False
# Set when this copy is going away (update/reload/off). A cancellation on unload
# can be swallowed in the model's HTTP call, so the going-away copy also checks
# this after it has its move and bails before touching the board or the disk, so
# two copies can never both play (D174b / CK23).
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
    return _ctx.data_dir / "game.json" if _ctx is not None else None


def _save_game() -> None:
    """Keep the game on disk, so a plugin update or a Core restart goes on with it (M328)."""
    path = _game_file()
    board: Board | None = _state["board"]
    if path is None:
        return
    data = {k: v for k, v in _state.items() if k != "board"}
    if board is not None:
        data["board"] = {
            "squares": board.squares,
            "white_to_move": board.white_to_move,
            "history": board.history,
            "quiet": board.quiet,
            "seen": [[list(k[0]), k[1], n] for k, n in board.seen.items()],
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
                [str(x) for x in raw.get("history", [])],
                int(raw.get("quiet", 0)),
                {(tuple(k), bool(w)): int(n) for k, w, n in raw.get("seen", [])},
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
    # The board picks its own moments, so the Director's debounce must not drop them (SDK 1.9).
    takes = inspect.signature(_ctx.publish).parameters
    newer = "paced" in takes or any(p.kind is p.VAR_KEYWORD for p in takes.values())
    paced = {"paced": True} if newer else {}
    try:
        await _ctx.publish(text, kind="board", ttl_s=60, requires_reply=speak, **paced)
    except RuntimeError:
        pass


# As in chess (live checks 2026-12-23): «ты двинула» to a person nobody had told her about.
# No example of what not to say: «ты сдалась», «что ты задумала» came back 5 times
# in 10 lines while the ask forbade them by name (live check 2026-12-29).
NO_GENDER = (
    " Speak to the person as «you», never about them. Unless you know whether they are a man or a woman, let no word"
    " show it: in Russian and Ukrainian use only the present or the future tense about them («ходишь», «берёшь»,"
    " «сдаёшься»), and the past tense only about a piece."
)


def _standing() -> int:
    """How she stands, a man being 100, cut where the game is decided."""
    return max(-DECIDED, min(DECIDED, _state["score"]))


def _worth_a_word(moves: list[dict], turn: int) -> bool:
    """A new king, two or more pieces at once, or a game that has turned.

    One piece for one is an ordinary exchange, and in draughts there is one
    every few moves.
    """
    return (
        abs(turn) >= SWING
        or any(m.get("crowned") or len(m.get("took") or []) > 1 for m in moves)
    )


def board_news(
    moves: list[dict],
    result: str,
    rng: random.Random = _rng,
    plan: str = "",
    now: str = "",
    turn: int = 0,
    silent: int = QUIET_MOVES,
) -> tuple[str, bool]:
    """What she is told about the latest moves, and whether to answer out loud.

    `turn` is how far the score moved since she last spoke, `silent` how many
    of the person's moves have passed since then.
    """
    lines = []
    for m in moves:
        who = "The person" if m["by"] == "you" else "You"
        took = m.get("took") or []
        # No squares: she read them out, and took the one a man left for the one it took.
        if took:
            whose = "your" if m["by"] == "you" else "the person's"
            line = f"{who} took " + (f"one of {whose} pieces" if len(took) == 1 else f"{len(took)} of {whose} pieces in one go")
        else:
            line = f"{who} moved a piece"
        if m.get("crowned"):
            line += ", and the piece became a king"
        lines.append(line + ".")
    if result:
        lines.append(f"The game is over: {result}.")
    elif abs(turn) >= SWING:
        lines.append(f"By your count the game has turned {'your' if turn > 0 else 'their'} way.")
    if plan and not result:
        lines.append(f"Your plan, as you chose your move: {plan}")
    if now:
        # Every line she hears carries where the game stands, so she never guesses the count.
        lines.append(f"Now: {now}")
    speak = (
        bool(result)
        or (silent >= REST_MOVES and _worth_a_word(moves, turn))
        or (silent >= QUIET_MOVES and rng.random() < CHAT_CHANCE)
    )
    ask = REMARK_ASK if speak else " Just keep it in mind; no need to answer."
    return "On the 3D draughts board: " + " ".join(lines) + ask + NO_GENDER, speak


def _her_name(request: dict) -> str:
    """The active character's name, as Core tells it with the owner's calls (SDK 1.20); '' before that."""
    companion = (request.get("from") or {}).get("companion") or {}
    return str(companion.get("name") or "")


async def app_call(request: dict) -> dict:
    """The board's requests: {"op": "state" | "move" | "new" | "resign" | "settings", ...}."""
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
            _later(_answer_on_board(board, len(_state["moves"])))
    if op == "settings":
        for key in ("walk", "sound", "bar"):
            if isinstance(request.get(key), bool):
                _settings[key] = request[key]
                _save_settings()
        return board_state()
    if op == "new":
        board = Board.start()
        _start(board, str(request.get("person_plays") or "white"), _state["level"])
        score = await _score_words()
        await _tell_her(
            "The person started a new game of draughts with you on the 3D board. "
            + (f"{score} " if score else "")
            + f"Now: {situation(board)} Say something short to start."
            + NO_GENDER
        )
        # She thinks over her first move while the board waits (a poll picks it up).
        _later(_answer_on_board(board, 0))
        return board_state()
    if op == "resign":
        if resign():
            _later(
                _tell_her(
                    "On the 3D draughts board: " + resigned_words()
                    + RESIGN_ASK
                    + NO_GENDER
                )
            )
        return board_state()
    if op == "move":
        uci = str(request.get("uci") or "")
        before = len(_state["moves"])
        done = person_move(uci)
        if "error" in done:
            return {**board_state(), "error": done["error"]}
        _later(_answer_on_board(_state["board"], before))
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



async def _answer_on_board(board: Board, before: int) -> None:
    """Her move on the board, then the news of both moves, once the board has shown them."""
    await _her_turn(board)
    if _gone:
        # This copy is going away: _her_turn made no move, so saving now would
        # write a board without her move (fewer moves than the live copy) and
        # tell her about a move that never happened (D174b / CK23).
        return
    moves = _state["moves"][before:]
    if _state["board"] is not board or not moves or _state["result"] == RESIGNED:
        return  # another game, or one resigned while she thought: she knows of that already
    hers = any(m["by"] == "her" and not m.get("engine") for m in moves)
    _state["silent"] += sum(m["by"] == "you" for m in moves)
    text, speak = board_news(
        moves,
        _state["result"],
        plan=_state["plan"] if hers and _state["plan_fits"] else "",
        now=situation(board),
        turn=_standing() - _state["told"],
        silent=_state["silent"],
    )
    if speak:
        _state.update(told=_standing(), silent=0)
    _save_game()
    await _tell_her(text, speak=speak, delay_s=news_delay(walk=bool(_settings["walk"]), speak=speak))


class BoardWatch(Sensor):
    """Keeps the plugin able to tell her about board moves while a conversation runs."""

    name = "checkers board"

    async def run(self, ctx: PluginContext) -> None:
        await asyncio.Event().wait()


async def checkers_new_game(
    params: FunctionCallParams, person_plays: str = "white", level: str = "normal"
):
    """Start a new game of draughts (checkers) with the person; any game in progress is dropped.

    Args:
        person_plays: "white" or "black", the side the person takes; white moves first.
        level: "easy", "normal" or "hard": how well she plays.
    """
    await params.result_callback(await new_game(person_plays, level))


async def checkers_move(params: FunctionCallParams, move_text: str):
    """Play the person's draughts move, then make hers; returns both and the board.

    Args:
        move_text: The person's move as squares, e.g. "c3-d4", or a capture "c3:e5", or a chain "c3:e5:g3". Taking is compulsory.

    You chose your own move: say it in a few words. `your_plan` is the plan you chose it by: keep it to yourself unless asked.
    """
    await params.result_callback(await move(move_text))


async def checkers_board(params: FunctionCallParams):
    """Show the current draughts game: the board, the recent moves, the result if over."""
    board = _state["board"]
    await params.result_callback(_summary(board) if board else {"error": "no game in progress"})


async def checkers_situation(params: FunctionCallParams):
    """How the draughts game stands: pieces and kings on each side, who is ahead, whose move.

    Call it whenever the person asks how the game is going, how many pieces
    are left, or who is winning; answer only from what it returns.
    """
    await params.result_callback({"situation": situation()})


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
    _record_result("Checkers")
    return True


async def checkers_resign(params: FunctionCallParams):
    """The person resigns the draughts game."""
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


async def checkers_tile() -> dict:
    """The "Checkers" tile: whose move, and the last moves."""
    board = _state["board"]
    if board is None:
        return {"value": "—", "caption": ""}
    key, moves = _tile_key(board), " ".join(board.history[-6:])
    words = {language: {"value": said[key]} for language, said in _TILE_WORDS.items()}
    return {**words["en"], "caption": moves, "words": words}


TITLE = {"en": "Checkers", "uk": "Шашки", "ru": "Шашки", "es": "Damas", "ja": "チェッカー"}

# The page's buttons she may point at, each marked `data-aiko` in page/index.html.
PLACES = {
    "new_white": {"en": "New game as white", "uk": "Нова партія білими", "ru": "Новая партия белыми", "es": "Nueva partida con blancas", "ja": "白で新しいゲーム"},
    "new_black": {"en": "New game as black", "uk": "Нова партія чорними", "ru": "Новая партия чёрными", "es": "Nueva partida con negras", "ja": "黒で新しいゲーム"},
    "resign": {"en": "Resign", "uk": "Здатися", "ru": "Сдаться", "es": "Rendirse", "ja": "投了"},
    "sound": {"en": "Sound", "uk": "Звук", "ru": "Звук", "es": "Sonido", "ja": "サウンド"},
    "animations": {"en": "Animations", "uk": "Анімації", "ru": "Анимации", "es": "Animaciones", "ja": "アニメーション"},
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
    ctx.add_tool(checkers_new_game)
    ctx.add_tool(checkers_move)
    ctx.add_tool(checkers_board)
    ctx.add_tool(checkers_resign)
    ctx.add_tool(checkers_situation)
    ctx.add_widget("game", TITLE, checkers_tile)
    ctx.add_sensor(BoardWatch())
    if PAGE.exists():
        page = PAGE.read_text("utf-8")
        try:
            # SDK 1.16: spots of the page she may point at ("where do I start a new game?").
            ctx.add_app("board", TITLE, page, app_call, places=PLACES)
        except TypeError:
            ctx.add_app("board", TITLE, page, app_call)
