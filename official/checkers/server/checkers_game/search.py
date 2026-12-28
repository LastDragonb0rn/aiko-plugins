"""How strong a draughts move is: the search that keeps her from giving pieces away.

A language model cannot count a capture that answers its move, so before she
chooses, every legal move is searched here and only the sound ones are offered
to her (owner, 2026-12-28: "prepare the moves for her in code, so that she
does not throw her pieces away").

The rules are those of `engine.py`, written again on bit masks because a
search visits hundreds of thousands of positions: bit n of a mask is square n
of the board (a1 = 0 ... h8 = 63). `tests/test_checkers.py` holds the two
move generators to the same answers.

A position is `(men, kings, their_men, their_kings, white)`: the pieces of
the side to move first, and whether that side is white. Scores are from the
side to move, a man being 100.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass

from .engine import QUIET_LIMIT, Board, Move

MAN, KING = 100, 300
WIN = 100_000

Position = tuple[int, int, int, int, bool]
Step = tuple[int, int, int, bool]  # start, end and taken squares as masks; crowned

_DARK = sum(1 << s for s in range(64) if (s % 8 + s // 8) % 2 == 0)
_NOT_A = sum(1 << s for s in range(64) if s % 8 != 0)
_NOT_H = sum(1 << s for s in range(64) if s % 8 != 7)
_TOP, _BOTTOM = 0xFF << 56, 0xFF

# For each square and diagonal, the squares along it as masks, nearest first.
_DIAGONALS = ((1, 1), (-1, 1), (1, -1), (-1, -1))
_RAYS: dict[int, tuple[tuple[int, ...], ...]] = {}
for _s in range(64):
    _lines = []
    for _df, _dr in _DIAGONALS:
        _f, _r, _line = _s % 8 + _df, _s // 8 + _dr, []
        while 0 <= _f < 8 and 0 <= _r < 8:
            _line.append(1 << (_f + 8 * _r))
            _f, _r = _f + _df, _r + _dr
        if _line:
            _lines.append(tuple(_line))
    _RAYS[1 << _s] = tuple(_lines)


def position_of(board: Board) -> Position:
    """The board as masks, the side to move first."""
    masks = {"w": 0, "W": 0, "b": 0, "B": 0}
    for sq, piece in enumerate(board.squares):
        if piece:
            masks[piece] |= 1 << sq
    ours, theirs = ("w", "W"), ("b", "B")
    if not board.white_to_move:
        ours, theirs = theirs, ours
    return masks[ours[0]], masks[ours[1]], masks[theirs[0]], masks[theirs[1]], board.white_to_move


def _bits(mask: int):
    while mask:
        low = mask & -mask
        yield low
        mask ^= low


def _can_take(men: int, theirs: int, free: int) -> int:
    """The men that have something to take next to them."""
    return men & (
        (((theirs & _NOT_H & ((free & _NOT_A) >> 9)) & _NOT_A) >> 9)
        | (((theirs & _NOT_A & ((free & _NOT_H) >> 7)) & _NOT_H) >> 7)
        | (((theirs & _NOT_H & ((free & _NOT_A) << 7)) & _NOT_A) << 7)
        | (((theirs & _NOT_A & ((free & _NOT_H) << 9)) & _NOT_H) << 9)
    )


def _jumps(at: int, as_king: bool, theirs: int, free: int, taken: int) -> list[tuple[int, list[int]]]:
    """Each piece that can be taken from `at`, with the squares to land on."""
    out = []
    for line in _RAYS[at]:
        i = 0
        while as_king and i < len(line) and line[i] & free:
            i += 1
        if i >= len(line) - 1 or not line[i] & theirs or line[i] & taken:
            continue
        lands = []
        for land in line[i + 1 :]:
            if not land & free:
                break
            lands.append(land)
            if not as_king:
                break
        if lands:
            out.append((line[i], lands))
    return out


def _captures(at: int, as_king: bool, theirs: int, free: int, last: int) -> list[Step]:
    found: set[Step] = set()
    free |= at  # the piece has left its square

    def follow(sq: int, kinged: bool, taken: int) -> None:
        jumps = _jumps(sq, kinged, theirs, free, taken)
        if not jumps:
            if taken:
                found.add((at, sq, taken, kinged and not as_king))
            return
        for over, lands in jumps:
            now = taken | over
            if kinged and len(lands) > 1:
                # The king must land where the capture goes on, when it can.
                on = [land for land in lands if _jumps(land, True, theirs, free, now)]
                lands = on or lands
            for land in lands:
                follow(land, kinged or bool(land & last), now)

    follow(at, as_king, 0)
    return list(found)


def moves_of(p: Position) -> list[Step]:
    """Every legal move; two lines that take the same pieces to the same square count once."""
    men, kings, their_men, their_kings, is_white = p
    theirs = their_men | their_kings
    free = _DARK & ~(men | kings | theirs)
    last = _TOP if is_white else _BOTTOM
    out: list[Step] = []
    for at in _bits(_can_take(men, theirs, free)):
        out += _captures(at, False, theirs, free, last)
    for at in _bits(kings):
        out += _captures(at, True, theirs, free, last)
    if out:
        return out
    if is_white:
        for at in _bits(men & ((free & _NOT_A) >> 9)):
            out.append((at, at << 9, 0, bool(at << 9 & last)))
        for at in _bits(men & ((free & _NOT_H) >> 7)):
            out.append((at, at << 7, 0, bool(at << 7 & last)))
    else:
        for at in _bits(men & ((free & _NOT_H) << 9)):
            out.append((at, at >> 9, 0, bool(at >> 9 & last)))
        for at in _bits(men & ((free & _NOT_A) << 7)):
            out.append((at, at >> 7, 0, bool(at >> 7 & last)))
    for at in _bits(kings):
        for line in _RAYS[at]:
            for to in line:
                if not to & free:
                    break
                out.append((at, to, 0, False))
    return out


def after(p: Position, step: Step) -> Position:
    """The position once the move is played, seen from the other side."""
    men, kings, their_men, their_kings, is_white = p
    start, end, taken, crowned = step
    if men & start:
        men ^= start
        if crowned:
            kings |= end
        else:
            men |= end
    else:
        kings = kings & ~start | end
    return their_men & ~taken, their_kings & ~taken, men, kings, not is_white


# ---- what a position is worth --------------------------------------------------

_CENTRE = sum(1 << s for s in range(64) if 2 <= s % 8 <= 5 and 2 <= s // 8 <= 5) & _DARK
_EDGE = sum(1 << s for s in range(64) if s % 8 in (0, 7)) & _DARK
# The long diagonal a1-h8: a king on it holds a draw against three.
_MAIN_ROAD = sum(1 << (9 * i) for i in range(8))
_ROWS = [0xFF << (8 * i) for i in range(8)]
# How much a man is worth by how far it has gone; the last steps count most.
_AHEAD = (0, 0, 3, 7, 13, 22, 38, 0)
# Two men on the back row that keep kings out: c1, e1 for white and d8, f8 for black.
_GUARDS = ((1 << 2) | (1 << 4), (1 << 59) | (1 << 61))


def _side(men: int, kings: int, is_white: bool, theirs_left: int) -> int:
    score = men.bit_count() * MAN + kings.bit_count() * KING
    for row in range(8):
        here = men & _ROWS[row]
        if here:
            score += here.bit_count() * _AHEAD[row if is_white else 7 - row]
    score += 4 * (men & _CENTRE).bit_count() - 2 * (men & _EDGE).bit_count()
    if theirs_left > 4:
        score += 7 * (men & _GUARDS[0 if is_white else 1]).bit_count()
    # A man with its own man behind it cannot be taken from the front.
    if is_white:
        behind = ((men & _NOT_H) << 9) | ((men & _NOT_A) << 7)
    else:
        behind = ((men & _NOT_A) >> 9) | ((men & _NOT_H) >> 7)
    score += 2 * (men & behind).bit_count()
    if kings & _MAIN_ROAD:
        score += 20
    return score


def worth(p: Position) -> int:
    """The position for the side to move, without looking ahead."""
    men, kings, their_men, their_kings, is_white = p
    mine, theirs = (men | kings).bit_count(), (their_men | their_kings).bit_count()
    score = _side(men, kings, is_white, theirs) - _side(their_men, their_kings, not is_white, mine)
    if mine != theirs:
        # Ahead, every exchange brings the win closer.
        lead = 24 - mine - theirs
        score += lead if mine > theirs else -lead
    # One king on the long diagonal draws against up to three pieces.
    if not their_men and their_kings.bit_count() == 1 and their_kings & _MAIN_ROAD and not men and mine <= 3:
        score //= 8
    elif not men and kings.bit_count() == 1 and kings & _MAIN_ROAD and not their_men and theirs <= 3:
        score //= 8
    return score


# ---- the search ----------------------------------------------------------------

class _OutOfTime(Exception):
    pass


class _Memo:
    """What one search remembers: positions it met, those of the game, moves that refuted something."""

    def __init__(self, seen: dict[Position, int], until: float | None) -> None:
        self.met: dict[Position, tuple[int, int, int, Step | None]] = {}
        self.good: dict[tuple[int, int], int] = {}
        self.seen = seen
        self.path: set[Position] = set()
        self.until = until
        self.nodes = 0


_EXACT, _LEAST, _MOST = 0, 1, 2
_NEAR_WIN = WIN - 1000


def _search(p: Position, depth: int, alpha: int, beta: int, ply: int, quiet: int, memo: _Memo) -> int:
    memo.nodes += 1
    if memo.until is not None and not memo.nodes & 255 and time.monotonic() > memo.until:
        raise _OutOfTime
    if quiet and (quiet >= QUIET_LIMIT or p in memo.path or memo.seen.get(p, 0) >= 2):
        return 0
    steps = moves_of(p)
    if not steps:
        return ply - WIN
    taking = bool(steps[0][2])
    if depth <= 0 and not taking:
        return worth(p)
    known = memo.met.get(p)
    first = None
    if known is not None:
        deep, kind, score, first = known
        # A win found at another depth of the tree is a different number of moves away.
        if deep >= depth and abs(score) < _NEAR_WIN and (
            kind == _EXACT or (kind == _LEAST and score >= beta) or (kind == _MOST and score <= alpha)
        ):
            return score
    if len(steps) > 1:
        good = memo.good
        steps.sort(
            key=lambda s: 1 << 40
            if s == first
            else (s[2].bit_count() << 30) + (s[3] << 29) + good.get((s[0], s[1]), 0),
            reverse=True,
        )
    # A forced answer or a capture is not a choice: it costs no depth.
    left = depth if taking or len(steps) == 1 else depth - 1
    if left == depth and ply > 40:
        left = depth - 1
    low, best, chosen = alpha, -WIN * 2, None
    memo.path.add(p)
    try:
        for i, step in enumerate(steps):
            still = quiet + 1 if not step[2] and p[1] & step[0] else 0
            child = after(p, step)
            if i and beta - alpha > 1:
                score = -_search(child, left, -alpha - 1, -alpha, ply + 1, still, memo)
                if alpha < score < beta:
                    score = -_search(child, left, -beta, -alpha, ply + 1, still, memo)
            else:
                score = -_search(child, left, -beta, -alpha, ply + 1, still, memo)
            if score > best:
                best, chosen = score, step
                if score > alpha:
                    alpha = score
                    if score >= beta:
                        if not taking:
                            at = (step[0], step[1])
                            memo.good[at] = memo.good.get(at, 0) + (depth * depth if depth > 0 else 0)
                        break
    finally:
        memo.path.discard(p)
    memo.met[p] = (depth, _LEAST if best >= beta else _MOST if best <= low else _EXACT, best, chosen)
    return best


@dataclass(frozen=True)
class Level:
    margin: int  # how much worse than the best a move may be; a man is 100
    most: int  # how many moves are offered at most
    depth: int  # always searched this deep
    seconds: float  # for looking deeper than that
    noise: int  # how far the engine's own pick may stray


# No margin reaches a man: whatever the level, nothing is given away for free.
LEVELS = {
    "easy": Level(60, 8, 4, 0.0, 40),
    "normal": Level(30, 6, 6, 1.5, 12),
    "hard": Level(15, 4, 6, 3.0, 0),
}
MAX_DEPTH = 24


def _seen(board: Board) -> dict[Position, int]:
    """The positions of the game so far, for the draw by repetition."""
    return {
        position_of(Board(list(squares), white_to_move)): n for (squares, white_to_move), n in board.seen.items()
    }


def _step_of(move: Move) -> Step:
    taken = 0
    for sq in move.taken:
        taken |= 1 << sq
    return 1 << move.start, 1 << move.end, taken, move.crowned


def rate(board: Board, level: str = "normal") -> list[tuple[Move, int]]:
    """Every legal move with its score, best first; a move far below the best only has a ceiling."""
    rules = LEVELS.get(level, LEVELS["normal"])
    p = position_of(board)
    until = time.monotonic() + rules.seconds
    memo = _Memo(_seen(board), None)
    memo.path.add(p)
    rated = [(m, 0) for m in sorted(board.legal_moves(), key=lambda m: -len(m.taken))]
    for depth in range(rules.depth, MAX_DEPTH + 1):
        if depth > rules.depth:
            if time.monotonic() > until or len(rated) < 2:
                break
            memo.until = until
        best, found = -WIN * 2, []
        try:
            for move, _ in rated:
                step = _step_of(move)
                still = board.quiet + 1 if not step[2] and p[1] & step[0] else 0
                floor = best - rules.margin - 1
                score = -_search(after(p, step), depth - 1, -WIN * 2, -floor, 1, still, memo)
                found.append((move, score))
                best = max(best, score)
        except _OutOfTime:
            break
        rated = sorted(found, key=lambda pair: -pair[1])
        if abs(best) > _NEAR_WIN:
            break
    return rated


def sound_moves(board: Board, level: str = "normal") -> list[tuple[Move, int]]:
    """The moves that give nothing away, strongest first, with their scores."""
    rules = LEVELS.get(level, LEVELS["normal"])
    rated = rate(board, level)
    if not rated:
        return []
    best = rated[0][1]
    return [pair for pair in rated if pair[1] >= best - rules.margin][: rules.most]


def best_move(board: Board, level: str = "normal", rng: random.Random | None = None) -> Move:
    """The engine's own pick, with a little noise on the easier levels."""
    moves = sound_moves(board, level)
    if not moves:
        raise ValueError("no legal moves")
    noise = LEVELS.get(level, LEVELS["normal"]).noise
    if not noise or len(moves) == 1:
        return moves[0][0]
    rng = rng or random.Random()
    return max(moves, key=lambda pair: pair[1] + rng.randint(-noise, noise))[0]
