"""Russian draughts (шашки) in the standard library.

The rules most people in Ukraine and Russia grew up with: an 8x8 board, the
dark squares only, white moves first. Men step diagonally forward and take
both forward and backward. Taking is compulsory, but any capturing line may
be chosen, and it must be followed to its end. A man that reaches the far
row becomes a king, even in the middle of a capture, and carries on taking
as a king. Kings fly: any distance along a diagonal, and they take a piece
at any distance and may land on any free square beyond it; if one of those
squares lets the capture go on, the king must land on such a square.
Taken pieces leave the board only when the whole capture is over, and no
piece can be jumped twice (the "Turkish strike" rule).

A side with no move left has lost. A game is drawn when the same position
comes up a third time, or after 30 moves in a row with only kings moving
and nothing taken.

A short alpha-beta search plays a fair casual game: meant for talking over
a game with a person, not for beating anyone strong.

Squares are numbered as on a chess board, a1 = 0 ... h8 = 63; a1 is dark.
A square holds "" (empty), "w" / "b" (a white or black man) or "W" / "B"
(a white or black king).
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field

FILES = "abcdefgh"
DIRECTIONS = ((1, 1), (-1, 1), (1, -1), (-1, -1))  # (file step, rank step)
MAN, KING = 100, 300
WIN = 100_000
# Kings-only moves in a row, with nothing taken, after which the game is a draw.
QUIET_LIMIT = 30


def square(name: str) -> int:
    """`c3` -> 18."""
    return FILES.index(name[0]) + 8 * (int(name[1]) - 1)


def name_of(sq: int) -> str:
    return FILES[sq % 8] + str(sq // 8 + 1)


def is_dark(sq: int) -> bool:
    return (sq % 8 + sq // 8) % 2 == 0


def white(piece: str) -> bool:
    return piece in ("w", "W")


def king(piece: str) -> bool:
    return piece in ("W", "B")


def _step(sq: int, df: int, dr: int) -> int:
    """The square one diagonal step away, or -1 off the board."""
    f, r = sq % 8 + df, sq // 8 + dr
    return f + 8 * r if 0 <= f < 8 and 0 <= r < 8 else -1


@dataclass(frozen=True)
class Move:
    """A move: the squares the piece stands on, start to end, and what it takes."""

    path: tuple[int, ...]
    taken: tuple[int, ...] = ()
    crowned: bool = False

    @property
    def start(self) -> int:
        return self.path[0]

    @property
    def end(self) -> int:
        return self.path[-1]

    @property
    def text(self) -> str:
        """`c3-d4` for a step, `c3:e5:g3` for a capture (the usual notation)."""
        return (":" if self.taken else "-").join(name_of(s) for s in self.path)


@dataclass
class Board:
    squares: list[str] = field(default_factory=lambda: [""] * 64)
    white_to_move: bool = True
    history: list[str] = field(default_factory=list)
    quiet: int = 0  # kings-only moves in a row with nothing taken
    seen: dict[tuple, int] = field(default_factory=dict)

    @classmethod
    def start(cls) -> Board:
        board = cls()
        for sq in range(64):
            if not is_dark(sq):
                continue
            rank = sq // 8
            if rank <= 2:
                board.squares[sq] = "w"
            elif rank >= 5:
                board.squares[sq] = "b"
        board.seen[board._key()] = 1
        return board

    def copy(self) -> Board:
        return Board(list(self.squares), self.white_to_move, list(self.history), self.quiet, dict(self.seen))

    def _key(self) -> tuple:
        return (tuple(self.squares), self.white_to_move)

    # ---- moves ----------------------------------------------------------------

    def legal_moves(self) -> list[Move]:
        """Every legal move of the side to move: the captures if there are any."""
        captures: list[Move] = []
        steps: list[Move] = []
        for sq, piece in enumerate(self.squares):
            if not piece or white(piece) != self.white_to_move:
                continue
            captures.extend(self._captures(sq, piece))
            if not captures:
                steps.extend(self._steps(sq, piece))
        return captures or steps

    def _last_row(self, sq: int, is_white: bool) -> bool:
        return sq // 8 == (7 if is_white else 0)

    def _steps(self, sq: int, piece: str) -> list[Move]:
        moves = []
        is_white = white(piece)
        for df, dr in DIRECTIONS:
            if king(piece):
                to = _step(sq, df, dr)
                while to >= 0 and not self.squares[to]:
                    moves.append(Move((sq, to)))
                    to = _step(to, df, dr)
            elif dr == (1 if is_white else -1):
                to = _step(sq, df, dr)
                if to >= 0 and not self.squares[to]:
                    moves.append(Move((sq, to), crowned=self._last_row(to, is_white)))
        return moves

    def _captures(self, start: int, piece: str) -> list[Move]:
        """Every complete capturing line from `start`."""
        is_white = white(piece)
        found: list[Move] = []

        def jumps(sq: int, as_king: bool, taken: tuple[int, ...]) -> list[tuple[int, int]]:
            """(taken square, landing square) for each single jump from `sq`."""
            out = []
            for df, dr in DIRECTIONS:
                over = _step(sq, df, dr)
                if as_king:
                    while over >= 0 and (not self.squares[over] or over == start):
                        over = _step(over, df, dr)
                if over < 0 or over in taken:
                    continue
                victim = self.squares[over]
                if not victim or over == start or white(victim) == is_white:
                    continue
                land = _step(over, df, dr)
                while land >= 0 and (not self.squares[land] or land == start):
                    out.append((over, land))
                    if not as_king:
                        break
                    land = _step(land, df, dr)
            return out

        def follow(sq: int, as_king: bool, path: tuple[int, ...], taken: tuple[int, ...], crowned: bool) -> None:
            options = jumps(sq, as_king, taken)
            if not options:
                if taken:
                    found.append(Move(path, taken, crowned))
                return
            # A king landing beyond a piece must pick a square the capture goes on
            # from, when there is one (grouped by the piece it took).
            by_victim: dict[int, list[int]] = {}
            for over, land in options:
                by_victim.setdefault(over, []).append(land)
            for over, lands in by_victim.items():
                nexts = []
                for land in lands:
                    now_king = as_king or self._last_row(land, is_white)
                    more = bool(jumps(land, now_king, taken + (over,)))
                    nexts.append((land, now_king, more))
                if as_king and any(more for _, _, more in nexts):
                    nexts = [n for n in nexts if n[2]]
                for land, now_king, _ in nexts:
                    follow(land, now_king, path + (land,), taken + (over,), crowned or (now_king and not as_king))

        follow(start, king(piece), (start,), (), False)
        return found

    def apply(self, move: Move) -> None:
        piece = self.squares[move.start]
        self.squares[move.start] = ""
        for sq in move.taken:
            self.squares[sq] = ""
        if move.crowned:
            piece = piece.upper()
        self.squares[move.end] = piece
        was_king_move = king(piece) and not move.crowned
        self.quiet = self.quiet + 1 if was_king_move and not move.taken else 0
        self.white_to_move = not self.white_to_move
        key = self._key()
        self.seen[key] = self.seen.get(key, 0) + 1

    def play(self, move: Move) -> str:
        """Play a move and return its notation (`c3:e5`)."""
        self.apply(move)
        self.history.append(move.text)
        return move.text

    def parse(self, text: str) -> Move | None:
        """A move from what a person says: `c3-d4`, `c3 d4`, `c3:e5:g3`, `cd4`... or just `d4`."""
        names = re.findall(r"[a-h][1-8]", text.lower().replace("х", ":"))
        if not names:
            return None
        wanted = [square(n) for n in names]
        legal = self.legal_moves()
        if len(wanted) == 1:
            to_there = [m for m in legal if m.end == wanted[0]]
            return to_there[0] if len(to_there) == 1 else None
        options = [m for m in legal if m.start == wanted[0] and m.end == wanted[-1]]
        # Squares named on the way must be on the line, in order.
        middle = wanted[1:-1]
        options = [m for m in options if _in_order(middle, list(m.path[1:-1]))]
        if not options:
            return None
        # Two lines to the same square: the one that takes most.
        return max(options, key=lambda m: len(m.taken))

    def outcome(self) -> str:
        """'' while the game goes on; 'no moves' (the side to move lost) or 'draw'."""
        if not self.legal_moves():
            return "no moves"
        if self.quiet >= QUIET_LIMIT or self.seen.get(self._key(), 0) >= 3:
            return "draw"
        return ""

    def count(self) -> dict[str, int]:
        out = {"w": 0, "W": 0, "b": 0, "B": 0}
        for piece in self.squares:
            if piece:
                out[piece] += 1
        return out

    def text(self, white_bottom: bool = True) -> str:
        """The board as rows of letters, for the model to read."""
        rows = []
        ranks = range(7, -1, -1) if white_bottom else range(8)
        files = range(8) if white_bottom else range(7, -1, -1)
        for rank in ranks:
            row = "".join(self.squares[f + 8 * rank] or "." for f in files)
            rows.append(f"{rank + 1} {row}")
        letters = "".join(FILES[f] for f in files)
        rows.append(f"  {letters}")
        return "\n".join(rows)

    # ---- search ---------------------------------------------------------------

    def evaluate(self) -> int:
        """From white's side: material, men closer to crowning, the centre."""
        score = 0
        for sq, piece in enumerate(self.squares):
            if not piece:
                continue
            rank, file = sq // 8, sq % 8
            if king(piece):
                value = KING
            else:
                ahead = rank if white(piece) else 7 - rank
                value = MAN + ahead * 6 + (4 if 2 <= file <= 5 else 0)
                # A man on its own back row guards it from enemy kings.
                if ahead == 0:
                    value += 5
            score += value if white(piece) else -value
        return score


def _in_order(wanted: list[int], path: list[int]) -> bool:
    i = 0
    for sq in path:
        if i < len(wanted) and sq == wanted[i]:
            i += 1
    return i == len(wanted)


def _search(board: Board, depth: int, alpha: int, beta: int, ply: int) -> int:
    moves = board.legal_moves()
    if not moves:
        return -WIN + ply
    if depth <= 0 and not moves[0].taken:
        value = board.evaluate()
        return value if board.white_to_move else -value
    if depth <= -4:  # captures are followed a little past the horizon, not forever
        value = board.evaluate()
        return value if board.white_to_move else -value
    moves.sort(key=lambda m: (-len(m.taken), -m.crowned))
    for move in moves:
        child = board.copy()
        child.apply(move)
        score = -_search(child, depth - 1, -beta, -alpha, ply + 1)
        if score > alpha:
            alpha = score
            if alpha >= beta:
                break
    return alpha


DEPTH = {"easy": 1, "normal": 4, "hard": 6}


def best_move(board: Board, level: str = "normal", rng: random.Random | None = None) -> Move:
    """Her move. Easy plays loosely; normal and hard look further ahead."""
    rng = rng or random.Random()
    moves = board.legal_moves()
    if len(moves) == 1:
        return moves[0]
    depth = DEPTH.get(level, 4)
    scored = []
    for move in moves:
        child = board.copy()
        child.apply(move)
        scored.append((-_search(child, depth - 1, -WIN * 2, WIN * 2, 1), move))
    best = max(s for s, _ in scored)
    # Among moves about as good as the best one, pick at random so games differ;
    # easy also allows clearly weaker ones.
    slack = 120 if level == "easy" else 8
    near = [m for s, m in scored if s >= best - slack]
    return rng.choice(near)
