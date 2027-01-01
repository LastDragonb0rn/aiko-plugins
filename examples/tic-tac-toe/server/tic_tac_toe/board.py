"""The rules of tic-tac-toe, with nothing of Aiko in them.

Side 0 plays X and moves first, side 1 plays O. Cells are `[row, column]`
from 0; people and her model read them as on the page: a letter for the
column, a number for the row, "A1" at the top left, "B2" in the middle.
"""

from __future__ import annotations

SIZE = 3
EMPTY = -1
#: `winner` while nobody has won, and after a draw.
NOBODY, DRAW = -1, -2
MARKS = ("X", "O")

Cell = tuple[int, int]

LINES: list[list[Cell]] = [
    *[[(r, c) for c in range(SIZE)] for r in range(SIZE)],
    *[[(r, c) for r in range(SIZE)] for c in range(SIZE)],
    [(i, i) for i in range(SIZE)],
    [(i, SIZE - 1 - i) for i in range(SIZE)],
]


def cell_name(cell) -> str:
    return f"{'ABC'[cell[1]]}{cell[0] + 1}"


def free_cells(board: list[list[int]]) -> list[Cell]:
    return [(r, c) for r in range(SIZE) for c in range(SIZE) if board[r][c] == EMPTY]


def won_line(board: list[list[int]]) -> list[Cell]:
    """The three cells in a row of one side, or []."""
    for line in LINES:
        marks = {board[r][c] for r, c in line}
        if len(marks) == 1 and EMPTY not in marks:
            return line
    return []


class Board:
    """One game between two seats; `seats[0]` plays X and begins."""

    def __init__(self, seats: list[str]) -> None:
        if len(seats) != 2:
            raise ValueError("tic-tac-toe is for two")
        self.seats = list(seats)
        self.cells = [[EMPTY] * SIZE for _ in range(SIZE)]
        self.turn = 0
        self.last: Cell | None = None
        self.line: list[Cell] = []
        self.winner = NOBODY

    @property
    def over(self) -> bool:
        return self.winner != NOBODY

    def waiting(self) -> list[str]:
        return [] if self.over else [self.seats[self.turn]]

    def legal(self, seat: str) -> list[Cell]:
        return free_cells(self.cells) if seat in self.waiting() else []

    def put(self, seat: str, cell) -> None:
        """Put `seat`'s mark on a cell; ValueError when that is not allowed."""
        if seat not in self.waiting():
            raise ValueError("not your move")
        try:
            r, c = cell
        except (TypeError, ValueError):
            raise ValueError("no such cell") from None
        if type(r) is not int or type(c) is not int or not (0 <= r < SIZE and 0 <= c < SIZE):
            raise ValueError("no such cell")
        if self.cells[r][c] != EMPTY:
            raise ValueError("that cell is taken")
        self.cells[r][c] = self.turn
        self.last = (r, c)
        self.line = won_line(self.cells)
        if self.line:
            self.winner = self.turn
        elif not free_cells(self.cells):
            self.winner = DRAW
        else:
            self.turn = 1 - self.turn
