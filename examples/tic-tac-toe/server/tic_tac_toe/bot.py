"""The stand-in that moves for her only when her own brain is out.

It wins when it can, blocks when it must, then likes the middle and the
corners. It does not look for forks, so a person can beat it.
"""

from __future__ import annotations

import random

from .board import EMPTY, LINES, Cell, free_cells


def finishing(board: list[list[int]], side: int) -> list[Cell]:
    """The empty cells that give `side` three in a row at once."""
    out = []
    for line in LINES:
        marks = [board[r][c] for r, c in line]
        if marks.count(side) == 2 and EMPTY in marks:
            out.append(line[marks.index(EMPTY)])
    return out


def bot_cell(board: list[list[int]], side: int, rng: random.Random) -> Cell | None:
    free = free_cells(board)
    if not free:
        return None
    corners = [cell for cell in free if cell[0] != 1 and cell[1] != 1]
    middle = [(1, 1)] if (1, 1) in free else []
    best = finishing(board, side) or finishing(board, 1 - side) or middle or corners or free
    return rng.choice(best)
