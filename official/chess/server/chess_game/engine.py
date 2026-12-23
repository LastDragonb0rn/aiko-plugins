"""A small, complete chess engine in the standard library.

Legal moves (castling, en passant, promotion), check, mate and stalemate,
standard algebraic notation both ways, and a short alpha-beta search that
plays a fair club game. It also says which moves give nothing away
(`sound_moves`): she chooses among those.
"""

from __future__ import annotations

import math
import random
import re
import time
from dataclasses import dataclass, field
from typing import NamedTuple

FILES = "abcdefgh"
VALUES = {"P": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 0}
KNIGHT = (-17, -15, -10, -6, 6, 10, 15, 17)
KING = (-9, -8, -7, -1, 1, 7, 8, 9)
BISHOP = (-9, -7, 7, 9)
ROOK = (-8, -1, 1, 8)
MATE = 100_000
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"


def square(name: str) -> int:
    """`e4` -> 28 (a1 is 0, h8 is 63)."""
    return FILES.index(name[0]) + 8 * (int(name[1]) - 1)


def name_of(sq: int) -> str:
    return FILES[sq % 8] + str(sq // 8 + 1)


def _steps(sq: int, steps: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(
        sq + d for d in steps if 0 <= sq + d < 64 and abs((sq + d) % 8 - sq % 8) <= 2
    )


def _ray(sq: int, step: int) -> tuple[int, ...]:
    """The squares a slider passes from `sq` in one direction, to the edge."""
    out = []
    while 0 <= sq + step < 64 and abs((sq + step) % 8 - sq % 8) <= 1:
        sq += step
        out.append(sq)
    return tuple(out)


# Worked out once: the search asks for them hundreds of thousands of times.
_KNIGHT_TO = [_steps(sq, KNIGHT) for sq in range(64)]
_KING_TO = [_steps(sq, KING) for sq in range(64)]
_BISHOP_RAYS = [tuple(r for d in BISHOP if (r := _ray(sq, d))) for sq in range(64)]
_ROOK_RAYS = [tuple(r for d in ROOK if (r := _ray(sq, d))) for sq in range(64)]
_RAYS = {
    "B": _BISHOP_RAYS,
    "R": _ROOK_RAYS,
    "Q": [b + r for b, r in zip(_BISHOP_RAYS, _ROOK_RAYS, strict=True)],
}


def _white(piece: str) -> bool:
    return piece.isupper()


class Move(NamedTuple):
    start: int
    end: int
    promotion: str = ""  # "Q", "R", "B" or "N", upper case

    @property
    def uci(self) -> str:
        return name_of(self.start) + name_of(self.end) + self.promotion.lower()


@dataclass
class Board:
    squares: list[str] = field(default_factory=lambda: [""] * 64)
    white_to_move: bool = True
    castling: str = "KQkq"
    en_passant: int = -1
    history: list[str] = field(default_factory=list)  # SAN of every move played

    @classmethod
    def start(cls) -> Board:
        board = cls()
        rows = START.split("/")
        for rank_index, row in enumerate(rows):
            rank = 7 - rank_index
            file = 0
            for char in row:
                if char.isdigit():
                    file += int(char)
                else:
                    board.squares[rank * 8 + file] = char
                    file += 1
        return board

    def copy(self) -> Board:
        return Board(
            list(self.squares),
            self.white_to_move,
            self.castling,
            self.en_passant,
            list(self.history),
        )

    # -- attacks and moves ---------------------------------------------------------

    def attacked(self, sq: int, by_white: bool) -> bool:
        """Whether a piece of that colour attacks `sq`."""
        s = self.squares
        file = sq % 8
        pawn = "P" if by_white else "p"
        for step in (-9, -7) if by_white else (7, 9):
            src = sq + step
            if 0 <= src < 64 and abs(src % 8 - file) == 1 and s[src] == pawn:
                return True
        knight, king = ("N", "K") if by_white else ("n", "k")
        for src in _KNIGHT_TO[sq]:
            if s[src] == knight:
                return True
        for src in _KING_TO[sq]:
            if s[src] == king:
                return True
        for rays, kinds in (
            (_BISHOP_RAYS[sq], "BQ" if by_white else "bq"),
            (_ROOK_RAYS[sq], "RQ" if by_white else "rq"),
        ):
            for ray in rays:
                for src in ray:
                    piece = s[src]
                    if piece:
                        if piece in kinds:
                            return True
                        break
        return False

    def king_square(self, white: bool) -> int:
        return self.squares.index("K" if white else "k")

    def in_check(self, white: bool | None = None) -> bool:
        white = self.white_to_move if white is None else white
        return self.attacked(self.king_square(white), not white)

    def _pseudo(self, captures: bool = False) -> list[Move]:
        """Moves by the way pieces go, the king's safety not checked; or only
        the captures and the pawns that queen."""
        s = self.squares
        white = self.white_to_move
        mine, theirs = ("PNBRQK", "pnbrqk") if white else ("pnbrqk", "PNBRQK")
        moves: list[Move] = []
        for sq, piece in enumerate(s):
            if not piece or piece not in mine:
                continue
            kind = piece.upper()
            if kind == "P":
                file = sq % 8
                forward = 8 if white else -8
                last_rank = 7 if white else 0
                home_rank = 1 if white else 6
                one = sq + forward
                if not s[one] and (not captures or one // 8 == last_rank):
                    moves += self._pawn_moves(sq, one, last_rank)
                    two = one + forward
                    if sq // 8 == home_rank and not s[two] and not captures:
                        moves.append(Move(sq, two))
                for side in (-1, 1):
                    if not 0 <= file + side < 8:
                        continue
                    dst = one + side
                    if (s[dst] and s[dst] in theirs) or dst == self.en_passant:
                        moves += self._pawn_moves(sq, dst, last_rank)
            elif kind in "NK":
                for dst in (_KNIGHT_TO if kind == "N" else _KING_TO)[sq]:
                    there = s[dst]
                    if there in theirs if there else not captures:
                        moves.append(Move(sq, dst))
            else:
                for ray in _RAYS[kind][sq]:
                    for dst in ray:
                        there = s[dst]
                        if there:
                            if there in theirs:
                                moves.append(Move(sq, dst))
                            break
                        if not captures:
                            moves.append(Move(sq, dst))
        if not captures:
            moves += self._castles()
        return moves

    @staticmethod
    def _pawn_moves(start: int, end: int, last_rank: int) -> list[Move]:
        if end // 8 == last_rank:
            return [Move(start, end, p) for p in "QRBN"]
        return [Move(start, end)]

    def _castles(self) -> list[Move]:
        white = self.white_to_move
        rank = 0 if white else 7
        king = rank * 8 + 4
        if not any(c in self.castling for c in ("KQ" if white else "kq")):
            return []
        if self.squares[king] != ("K" if white else "k") or self.in_check(white):
            return []
        out = []
        short, long_ = ("K", "Q") if white else ("k", "q")
        s = self.squares
        if short in self.castling and not s[king + 1] and not s[king + 2]:
            if not self.attacked(king + 1, not white) and not self.attacked(king + 2, not white):
                out.append(Move(king, king + 2))
        if long_ in self.castling and not s[king - 1] and not s[king - 2] and not s[king - 3]:
            if not self.attacked(king - 1, not white) and not self.attacked(king - 2, not white):
                out.append(Move(king, king - 2))
        return out

    def legal_moves(self) -> list[Move]:
        out = []
        for move in self._pseudo():
            after = self.copy()
            after._apply(move)
            if not after.in_check(not after.white_to_move):
                out.append(move)
        return out

    def _apply(self, move: Move) -> None:
        s = self.squares
        piece = s[move.start]
        kind = piece.upper()
        white = _white(piece)
        if kind == "P" and move.end == self.en_passant:
            s[move.end + (-8 if white else 8)] = ""
        if kind == "K" and abs(move.end - move.start) == 2:
            rook_from, rook_to = (
                (move.start + 3, move.start + 1)
                if move.end > move.start
                else (move.start - 4, move.start - 1)
            )
            s[rook_to], s[rook_from] = s[rook_from], ""
        s[move.end] = piece
        s[move.start] = ""
        if move.promotion:
            s[move.end] = move.promotion if white else move.promotion.lower()
        self.en_passant = (
            (move.start + move.end) // 2 if kind == "P" and abs(move.end - move.start) == 16 else -1
        )
        lost = ""
        for sq in (move.start, move.end):
            lost += {4: "KQ", 0: "Q", 7: "K", 60: "kq", 56: "q", 63: "k"}.get(sq, "")
        self.castling = "".join(c for c in self.castling if c not in lost)
        self.white_to_move = not self.white_to_move

    # -- notation ------------------------------------------------------------------

    def san(self, move: Move) -> str:
        """The move in standard algebraic notation, from this position."""
        piece = self.squares[move.start]
        kind = piece.upper()
        if kind == "K" and abs(move.end - move.start) == 2:
            text = "O-O" if move.end > move.start else "O-O-O"
        else:
            capture = bool(self.squares[move.end]) or (kind == "P" and move.end == self.en_passant)
            if kind == "P":
                text = (FILES[move.start % 8] + "x" if capture else "") + name_of(move.end)
                if move.promotion:
                    text += "=" + move.promotion
            else:
                others = [
                    m
                    for m in self.legal_moves()
                    if m.end == move.end
                    and m.start != move.start
                    and self.squares[m.start] == piece
                ]
                hint = ""
                if others:
                    if all(m.start % 8 != move.start % 8 for m in others):
                        hint = FILES[move.start % 8]
                    elif all(m.start // 8 != move.start // 8 for m in others):
                        hint = str(move.start // 8 + 1)
                    else:
                        hint = name_of(move.start)
                text = kind + hint + ("x" if capture else "") + name_of(move.end)
        after = self.copy()
        after._apply(move)
        if after.in_check():
            text += "#" if not after.legal_moves() else "+"
        return text

    def parse(self, text: str) -> Move | None:
        """A move the person said: `e2e4`, `e4`, `Nf3`, `exd5`, `O-O`, `e8=Q`."""
        raw = text.strip().replace("0", "O").replace("х", "x")
        clean = re.sub(r"[+#!?\s]", "", raw)
        legal = self.legal_moves()
        uci = clean.lower()
        for move in legal:
            if move.uci == uci or (not move.promotion and move.uci == uci[:4] and len(uci) == 4):
                if move.promotion and len(uci) == 4:
                    continue
                return move
        if re.fullmatch(r"[a-h][1-8][a-h][1-8]", uci):
            queen = [m for m in legal if m.uci == uci + "q"]
            if queen:
                return queen[0]
        wanted = (
            clean.replace("=", "")
            .replace("x", "")
            .replace("-", "")
            .upper()
            .replace("OOO", "O-O-O")
            .replace("OO", "O-O")
        )
        for move in legal:
            san = re.sub(r"[+#]", "", self.san(move))
            if san.replace("=", "").replace("x", "").upper() == wanted:
                return move
        return None

    def play(self, move: Move) -> str:
        """Make a legal move; returns its SAN."""
        text = self.san(move)
        self._apply(move)
        self.history.append(text)
        return text

    # -- state ---------------------------------------------------------------------

    def outcome(self) -> str:
        """ "" while the game goes on; else checkmate, stalemate or draw."""
        if not self.legal_moves():
            return "checkmate" if self.in_check() else "stalemate"
        pieces = sorted(p.upper() for p in self.squares if p and p.upper() != "K")
        if pieces in ([], ["B"], ["N"]):
            return "draw"
        return ""

    def text(self, white_bottom: bool = True) -> str:
        """The board as eight lines of letters (upper case white), rank 8 first for white."""
        ranks = range(7, -1, -1) if white_bottom else range(8)
        files = range(8) if white_bottom else range(7, -1, -1)
        lines = []
        for rank in ranks:
            row = "".join(self.squares[rank * 8 + f] or "." for f in files)
            lines.append(f"{rank + 1} {row}")
        lines.append("  " + "".join(FILES[f] for f in files))
        return "\n".join(lines)

    # -- search --------------------------------------------------------------------

    def evaluate(self) -> int:
        """Material and where the pieces stand, from the side to move's point of view."""
        score = 0
        heavy = 0  # queens, rooks and minor pieces left: few of them is an endgame
        kings = [0, 0]
        for sq, piece in enumerate(self.squares):
            if not piece:
                continue
            if piece == "K":
                kings[0] = sq
            elif piece == "k":
                kings[1] = sq ^ 56
            else:
                score += _WORTH[piece][sq]
                if piece not in "Pp":
                    heavy += VALUES[piece.upper()]
        table = _KING_END if heavy <= ENDGAME else _KING_MIDDLE
        score += table[kings[0]] - table[kings[1]]
        return score if self.white_to_move else -score

    def after(self, move: Move) -> Board:
        """The position after a move, without the record of moves (the search needs none)."""
        board = Board(list(self.squares), self.white_to_move, self.castling, self.en_passant)
        board._apply(move)
        return board


# Where each piece likes to stand, rank 1 first, in hundredths of a pawn: the
# well-known "simplified evaluation function" tables. White's; black's are mirrored.
_TABLES = {
    "P": (0, 0, 0, 0, 0, 0, 0, 0, 5, 10, 10, -20, -20, 10, 10, 5, 5, -5, -10, 0, 0, -10, -5, 5,
          0, 0, 0, 20, 20, 0, 0, 0, 5, 5, 10, 25, 25, 10, 5, 5, 10, 10, 20, 30, 30, 20, 10, 10,
          50, 50, 50, 50, 50, 50, 50, 50, 0, 0, 0, 0, 0, 0, 0, 0),
    "N": (-50, -40, -30, -30, -30, -30, -40, -50, -40, -20, 0, 5, 5, 0, -20, -40,
          -30, 5, 10, 15, 15, 10, 5, -30, -30, 0, 15, 20, 20, 15, 0, -30,
          -30, 5, 15, 20, 20, 15, 5, -30, -30, 0, 10, 15, 15, 10, 0, -30,
          -40, -20, 0, 0, 0, 0, -20, -40, -50, -40, -30, -30, -30, -30, -40, -50),
    "B": (-20, -10, -10, -10, -10, -10, -10, -20, -10, 5, 0, 0, 0, 0, 5, -10,
          -10, 10, 10, 10, 10, 10, 10, -10, -10, 0, 10, 10, 10, 10, 0, -10,
          -10, 5, 5, 10, 10, 5, 5, -10, -10, 0, 5, 10, 10, 5, 0, -10,
          -10, 0, 0, 0, 0, 0, 0, -10, -20, -10, -10, -10, -10, -10, -10, -20),
    "R": (0, 0, 0, 5, 5, 0, 0, 0, -5, 0, 0, 0, 0, 0, 0, -5, -5, 0, 0, 0, 0, 0, 0, -5,
          -5, 0, 0, 0, 0, 0, 0, -5, -5, 0, 0, 0, 0, 0, 0, -5, -5, 0, 0, 0, 0, 0, 0, -5,
          5, 10, 10, 10, 10, 10, 10, 5, 0, 0, 0, 0, 0, 0, 0, 0),
    "Q": (-20, -10, -10, -5, -5, -10, -10, -20, -10, 0, 5, 0, 0, 0, 0, -10,
          -10, 5, 5, 5, 5, 5, 0, -10, 0, 0, 5, 5, 5, 5, 0, -5,
          -5, 0, 5, 5, 5, 5, 0, -5, -10, 0, 5, 5, 5, 5, 0, -10,
          -10, 0, 0, 0, 0, 0, 0, -10, -20, -10, -10, -5, -5, -10, -10, -20),
}
_KING_MIDDLE = (20, 30, 10, 0, 0, 10, 30, 20, 20, 20, 0, 0, 0, 0, 20, 20,
                -10, -20, -20, -20, -20, -20, -20, -10, -20, -30, -30, -40, -40, -30, -30, -20,
                *(-30, -40, -40, -50, -50, -40, -40, -30) * 4)
_KING_END = (-50, -30, -30, -30, -30, -30, -30, -50, -30, -30, 0, 0, 0, 0, -30, -30,
             -30, -10, 20, 30, 30, 20, -10, -30, -30, -10, 30, 40, 40, 30, -10, -30,
             -30, -10, 30, 40, 40, 30, -10, -30, -30, -10, 20, 30, 30, 20, -10, -30,
             -30, -20, -10, 0, 0, -10, -20, -30, -50, -40, -30, -20, -20, -30, -40, -50)
# At most this much besides pawns and kings, both sides together: an endgame.
ENDGAME = 2600
# A piece's worth on each square, signed: white's plus, black's minus.
_WORTH = {}
for _p, _t in _TABLES.items():
    _WORTH[_p] = [VALUES[_p] + v for v in _t]
    _WORTH[_p.lower()] = [-(VALUES[_p] + _t[sq ^ 56]) for sq in range(64)]


def _gain(board: Board, m: Move) -> int:
    """How promising a capture or a queening looks: big victim, small attacker first."""
    s = board.squares
    victim = s[m.end]
    if victim:
        gain = 10 * VALUES[victim.upper()] - VALUES[s[m.start].upper()] // 10
    elif m.end == board.en_passant and s[m.start] in "Pp":
        gain = 10 * VALUES["P"]
    else:
        gain = 0
    return gain + (9000 if m.promotion == "Q" else 0)


class _OutOfTime(Exception):
    pass


def _check_time(until: float | None) -> None:
    if until is not None and time.monotonic() > until:
        raise _OutOfTime


def _legal_after(board: Board, move: Move) -> Board | None:
    after = board.after(move)
    return None if after.attacked(after.king_square(board.white_to_move), not board.white_to_move) else after


def _quiet(board: Board, alpha: int, beta: int, until: float | None, ply: int = 0) -> int:
    """The score once the captures are over.

    Without this a search stops in the middle of an exchange: it counts a
    pawn just taken and not the queen lost for it a moment later.
    """
    _check_time(until)
    checked = ply < 4 and board.in_check()
    if checked:
        moves = board._pseudo()
        best = -MATE
    else:
        best = board.evaluate()
        if best >= beta:
            return best
        alpha = max(alpha, best)
        moves = board._pseudo(captures=True)
    moves.sort(key=lambda m: -_gain(board, m))
    for move in moves:
        after = _legal_after(board, move)
        if after is None:
            continue
        score = -_quiet(after, -beta, -alpha, until, ply + 1)
        best = max(best, score)
        if best >= beta:
            break
        alpha = max(alpha, best)
    return best


class _Memo:
    """What one search remembers: positions it met, and quiet moves that refuted something."""

    def __init__(self) -> None:
        self.met: dict[tuple, tuple[int, str, int, Move | None]] = {}
        self.good: dict[Move, int] = {}


def _has_pieces(board: Board) -> bool:
    """Whether the side to move has more than pawns: with pawns only, passing can be the best move."""
    return any(p in board.squares for p in ("NBRQ" if board.white_to_move else "nbrq"))


def _search(
    board: Board, depth: int, alpha: int, beta: int, until: float | None = None, memo: _Memo | None = None
) -> int:
    if depth <= 0:
        return _quiet(board, alpha, beta, until)
    _check_time(until)
    memo = memo or _Memo()
    key = (*board.squares, board.white_to_move, board.castling, board.en_passant)
    known = memo.met.get(key)
    first = None
    if known is not None:
        deep, kind, score, first = known
        if deep == depth and (
            kind == "exact" or (kind == "least" and score >= beta) or (kind == "most" and score <= alpha)
        ):
            return score
    if depth >= 3 and beta < MATE and _has_pieces(board) and not board.in_check():
        # Even passing would be good enough: no need to look for the best move.
        passed = Board(board.squares, not board.white_to_move, board.castling)
        if -_search(passed, depth - 3, -beta, 1 - beta, until, memo) >= beta:
            return beta
    low = alpha
    best, chosen = None, None
    moves = board._pseudo()
    moves.sort(key=lambda m: -100_000 if m == first else -(_gain(board, m) or min(400, memo.good.get(m, 0))))
    for move in moves:
        after = _legal_after(board, move)
        if after is None:
            continue
        score = -_search(after, depth - 1, -beta, -alpha, until, memo)
        if best is None or score > best:
            best, chosen = score, move
        if best >= beta:
            if not board.squares[move.end]:
                memo.good[move] = memo.good.get(move, 0) + depth * depth
            break
        alpha = max(alpha, best)
    if best is None:
        # A mate sooner is worth more: more depth is left.
        return -MATE - depth if board.in_check() else 0
    memo.met[key] = (depth, "least" if best >= beta else "most" if best <= low else "exact", best, chosen)
    return best


@dataclass(frozen=True)
class Level:
    margin: int  # how much worse than the best a move may be, in hundredths of a pawn
    most: int  # how many moves are offered at most
    seconds: float  # for looking deeper than MIN_DEPTH
    noise: int  # how far the engine's own pick may stray


# A pawn is 100, a knight 320: even a knight for a pawn is past every margin.
LEVELS = {
    "easy": Level(90, 12, 0.0, 60),
    "normal": Level(70, 8, 2.0, 25),
    "hard": Level(30, 5, 3.0, 0),
}
# Her move, every answer to it, then the captures: always searched to the end.
MIN_DEPTH = 2
MAX_DEPTH = 6


# Going straight back is offered only when it beats everything else by this much.
BACK_WORTH = 60


def _without_going_back(
    board: Board, moves: list[tuple[Move, int]], last: str
) -> list[tuple[Move, int]]:
    """Leave out the move that only undoes her last one (`last`, as `g1f3`).

    Offered both ways again and again, she moved a knight there and back
    eight times. It stays when it takes something, or is needed.
    """
    back = last[2:4] + last[:2]
    if len(back) != 4:
        return moves
    others = [p for p in moves if p[0].uci != back or board.squares[p[0].end]]
    if not others or moves[0][1] - others[0][1] > BACK_WORTH:
        return moves
    return others


def sound_moves(board: Board, level: str = "normal", last: str = "") -> list[tuple[Move, int]]:
    """The moves that give nothing away, strongest first, with their scores.

    Those within the level's margin of the best one, after a look at every
    answer to each and at the exchanges that follow. `last` is her own last
    move, so she is not sent straight back.
    """
    rules = LEVELS.get(level, LEVELS["normal"])
    until = time.monotonic() + rules.seconds
    memo = _Memo()
    rated = [(m, 0) for m in sorted(board.legal_moves(), key=lambda m: -_gain(board, m))]
    for depth in range(MIN_DEPTH, MAX_DEPTH + 1):
        if depth > MIN_DEPTH and time.monotonic() > until:
            break
        best = -MATE * 2
        found: list[tuple[Move, int]] = []
        try:
            for move, _ in rated:
                # Below the floor only "too bad" matters, not how bad.
                floor = best - rules.margin - 1
                score = -_search(
                    board.after(move), depth - 1, -MATE * 2, -floor,
                    None if depth == MIN_DEPTH else until, memo,
                )
                found.append((move, score))
                best = max(best, score)
        except _OutOfTime:
            break
        rated = sorted(found, key=lambda pair: -pair[1])
        if abs(best) >= MATE:
            break
    if not rated:
        return []
    best = rated[0][1]
    sound = [pair for pair in rated if pair[1] >= best - rules.margin]
    return _without_going_back(board, sound, last)[: rules.most]


def best_move(
    board: Board, level: str = "normal", rng: random.Random | None = None, last: str = ""
) -> Move:
    """The engine's own pick, with a little noise on the easier levels."""
    moves = sound_moves(board, level, last)
    if not moves:
        raise ValueError("no legal moves")
    noise = LEVELS.get(level, LEVELS["normal"]).noise
    if not noise or moves[0][1] >= MATE:
        return moves[0][0]
    rng = rng or random.Random()
    return max(moves, key=lambda pair: pair[1] + rng.randint(-noise, noise))[0]


# How far the bar looks ahead: her "normal" depth, fast enough after every move.
BAR_DEPTH = 2
# Lichess's curve from centipawns to the chance of winning (lichess.org/page/accuracy).
_WIN_SLOPE = 0.00368208


def white_share(board: Board, depth: int = BAR_DEPTH) -> int:
    """White's chance of winning, 0-100, for the "who is winning" bar.

    A short search from the side to move, turned to white's point of view,
    then the Lichess curve: equal is 50, a knight up is about 77, mate is 100
    or 0. A drawn finish is 50.
    """
    moves = board.legal_moves()
    if not moves:
        if not board.in_check():
            return 50
        return 0 if board.white_to_move else 100
    score = _search(board, depth, -MATE * 2, MATE * 2)
    if not board.white_to_move:
        score = -score
    if abs(score) >= MATE:
        return 100 if score > 0 else 0
    score = max(-2000, min(2000, score))
    share = 50 + 50 * (2 / (1 + math.exp(-_WIN_SLOPE * score)) - 1)
    return max(1, min(99, round(share)))
