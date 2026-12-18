"""How a companion plays reversi: corners first, never next to an empty corner, then mobility, a short look ahead."""

from __future__ import annotations

import random

from .board import SIZE, flips, moves

WEIGHTS = [
    [100, -25, 10, 5, 5, 10, -25, 100],
    [-25, -40, -2, -2, -2, -2, -40, -25],
    [10, -2, 2, 1, 1, 2, -2, 10],
    [5, -2, 1, 0, 0, 1, -2, 5],
    [5, -2, 1, 0, 0, 1, -2, 5],
    [10, -2, 2, 1, 1, 2, -2, 10],
    [-25, -40, -2, -2, -2, -2, -40, -25],
    [100, -25, 10, 5, 5, 10, -25, 100],
]


def _play(board, side, r, c):
    b = [list(row) for row in board]
    for y, x in flips(b, side, r, c):
        b[y][x] = side
    b[r][c] = side
    return b


def _value(board, side) -> float:
    pos = sum(WEIGHTS[r][c] * (1 if board[r][c] == side else -1 if board[r][c] == 1 - side else 0) for r in range(SIZE) for c in range(SIZE))
    mobility = len(moves(board, side)) - len(moves(board, 1 - side))
    return pos + 5 * mobility


def reversi_move(view: dict, seat: str, legal: dict, rng: random.Random) -> dict | None:
    options = [tuple(m) for m in legal.get("place", [])]
    if not options:
        return None
    side = int(view["turn"])
    board = view["board"]
    best, best_value = None, None
    for r, c in options:
        after = _play(board, side, r, c)
        replies = moves(after, 1 - side)
        # Assume the best reply by the same measure.
        worst = min((_value(_play(after, 1 - side, y, x), side) for y, x in replies), default=_value(after, side))
        value = worst + rng.random()
        if best_value is None or value > best_value:
            best, best_value = (r, c), value
    return {"action": "place", "cell": list(best)}


def cell_name(cell: list[int]) -> str:
    return f"{'abcdefgh'[cell[1]]}{cell[0] + 1}"
