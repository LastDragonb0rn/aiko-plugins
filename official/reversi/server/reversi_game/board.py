"""Reversi on an 8x8 board.

Dark (side 0) moves first from the usual four centre discs. A disc must
outflank at least one line of the other colour, which turns over. With no
such move a side passes; when neither can move, the side with more discs
wins (equal is a draw).
"""

from __future__ import annotations

SIZE = 8
DIRS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
EMPTY = -1


def start() -> list[list[int]]:
    b = [[EMPTY] * SIZE for _ in range(SIZE)]
    b[3][3] = b[4][4] = 1
    b[3][4] = b[4][3] = 0
    return b


def flips(board: list[list[int]], side: int, r: int, c: int) -> list[tuple[int, int]]:
    """The discs a disc of `side` at (r, c) would turn, [] if it may not go there."""
    if not (0 <= r < SIZE and 0 <= c < SIZE) or board[r][c] != EMPTY:
        return []
    out: list[tuple[int, int]] = []
    for dr, dc in DIRS:
        line = []
        y, x = r + dr, c + dc
        while 0 <= y < SIZE and 0 <= x < SIZE and board[y][x] == 1 - side:
            line.append((y, x))
            y, x = y + dr, x + dc
        if line and 0 <= y < SIZE and 0 <= x < SIZE and board[y][x] == side:
            out += line
    return out


def moves(board: list[list[int]], side: int) -> list[tuple[int, int]]:
    return [(r, c) for r in range(SIZE) for c in range(SIZE) if flips(board, side, r, c)]


def counts(board: list[list[int]]) -> list[int]:
    return [sum(row.count(s) for row in board) for s in (0, 1)]


class Reversi:
    """Two sides; teammates take the side's moves in turn."""

    def __init__(self, sides: list[list[str]]) -> None:
        if len(sides) != 2 or not all(sides):
            raise ValueError("reversi is two sides")
        self.sides = [list(s) for s in sides]
        self.board = start()
        self.turn = 0
        self.mover = [0, 0]
        self.last: dict = {}
        self.over = False
        self.winner = -1

    def side_of(self, seat: str) -> int:
        return next((i for i, m in enumerate(self.sides) if seat in m), -1)

    def player(self) -> str:
        m = self.sides[self.turn]
        return m[self.mover[self.turn] % len(m)]

    def waiting(self) -> list[str]:
        return [] if self.over else [self.player()]

    def legal(self, seat: str) -> dict:
        if seat not in self.waiting():
            return {}
        return {"place": [list(m) for m in moves(self.board, self.turn)]}

    def act(self, seat: str, move: dict) -> None:
        if seat not in self.waiting():
            raise ValueError("not your move")
        try:
            r, c = int(move["cell"][0]), int(move["cell"][1])
        except (KeyError, TypeError, ValueError, IndexError):
            raise ValueError("place a disc on a cell") from None
        turned = flips(self.board, self.turn, r, c)
        if not turned:
            raise ValueError("a disc must outflank at least one of theirs")
        self.board[r][c] = self.turn
        for y, x in turned:
            self.board[y][x] = self.turn
        self.last = {"side": self.turn, "seat": seat, "cell": [r, c], "turned": [list(t) for t in turned], "passed": False}
        self.mover[self.turn] += 1
        self._next()

    def _next(self) -> None:
        other = 1 - self.turn
        if moves(self.board, other):
            self.turn = other
        elif moves(self.board, self.turn):
            # The other side has no move and passes.
            self.last["passed"] = True
        else:
            self.over = True
            dark, light = counts(self.board)
            self.winner = 0 if dark > light else 1 if light > dark else -2

    def view(self, mine: set[str]) -> dict:
        return {
            "sides": self.sides,
            "board": [list(r) for r in self.board],
            "turn": self.turn,
            "counts": counts(self.board),
            "last": self.last,
            "over": self.over,
            # -1 while playing, -2 for a draw
            "winner": self.winner,
        }
