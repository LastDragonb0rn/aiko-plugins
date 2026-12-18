"""A small, complete chess engine in the standard library.

Legal moves (castling, en passant, promotion), check, mate and stalemate,
standard algebraic notation both ways, and a short alpha-beta search that
plays a fair casual game. It is meant for talking over a game, not for
beating anyone strong.
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field

FILES = "abcdefgh"
VALUES = {"P": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 0}
KNIGHT = (-17, -15, -10, -6, 6, 10, 15, 17)
KING = (-9, -8, -7, -1, 1, 7, 8, 9)
BISHOP = (-9, -7, 7, 9)
ROOK = (-8, -1, 1, 8)
MATE = 100_000
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"

# Centre squares are worth a little for knights and pawns: enough to make
# the engine develop instead of shuffling.
CENTRE = [0] * 64
for _sq in range(64):
    _f, _r = _sq % 8, _sq // 8
    CENTRE[_sq] = int(12 - 3 * (abs(3.5 - _f) + abs(3.5 - _r)))


def square(name: str) -> int:
    """`e4` -> 28 (a1 is 0, h8 is 63)."""
    return FILES.index(name[0]) + 8 * (int(name[1]) - 1)


def name_of(sq: int) -> str:
    return FILES[sq % 8] + str(sq // 8 + 1)


def _white(piece: str) -> bool:
    return piece.isupper()


@dataclass(frozen=True)
class Move:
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
        for step in KNIGHT:
            src = sq + step
            if 0 <= src < 64 and abs(src % 8 - file) <= 2 and s[src] == knight:
                return True
        for step in KING:
            src = sq + step
            if 0 <= src < 64 and abs(src % 8 - file) <= 1 and s[src] == king:
                return True
        sliders = (("B", "Q"), BISHOP), (("R", "Q"), ROOK)
        for kinds, steps in sliders:
            wanted = {k if by_white else k.lower() for k in kinds}
            for step in steps:
                cur = sq
                while True:
                    nxt = cur + step
                    if not 0 <= nxt < 64 or abs(nxt % 8 - cur % 8) > 1:
                        break
                    if s[nxt]:
                        if s[nxt] in wanted:
                            return True
                        break
                    cur = nxt
        return False

    def king_square(self, white: bool) -> int:
        return self.squares.index("K" if white else "k")

    def in_check(self, white: bool | None = None) -> bool:
        white = self.white_to_move if white is None else white
        return self.attacked(self.king_square(white), not white)

    def _pseudo(self) -> list[Move]:
        s = self.squares
        white = self.white_to_move
        moves: list[Move] = []
        for sq, piece in enumerate(s):
            if not piece or _white(piece) != white:
                continue
            kind = piece.upper()
            file = sq % 8
            if kind == "P":
                forward = 8 if white else -8
                last_rank = 7 if white else 0
                home_rank = 1 if white else 6
                one = sq + forward
                if 0 <= one < 64 and not s[one]:
                    moves += self._pawn_moves(sq, one, last_rank)
                    two = one + forward
                    if sq // 8 == home_rank and not s[two]:
                        moves.append(Move(sq, two))
                for side in (-1, 1):
                    if not 0 <= file + side < 8:
                        continue
                    dst = sq + forward + side
                    if not 0 <= dst < 64:
                        continue
                    if (s[dst] and _white(s[dst]) != white) or dst == self.en_passant:
                        moves += self._pawn_moves(sq, dst, last_rank)
            elif kind in "NK":
                for step in KNIGHT if kind == "N" else KING:
                    dst = sq + step
                    if (
                        0 <= dst < 64
                        and abs(dst % 8 - file) <= 2
                        and (kind == "N" or abs(dst % 8 - file) <= 1)
                    ):
                        if not s[dst] or _white(s[dst]) != white:
                            moves.append(Move(sq, dst))
            else:
                steps = {"B": BISHOP, "R": ROOK, "Q": BISHOP + ROOK}[kind]
                for step in steps:
                    cur = sq
                    while True:
                        nxt = cur + step
                        if not 0 <= nxt < 64 or abs(nxt % 8 - cur % 8) > 1:
                            break
                        if s[nxt]:
                            if _white(s[nxt]) != white:
                                moves.append(Move(sq, nxt))
                            break
                        moves.append(Move(sq, nxt))
                        cur = nxt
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
        """Material and a little centre, from the side to move's point of view."""
        score = 0
        for sq, piece in enumerate(self.squares):
            if not piece:
                continue
            value = VALUES[piece.upper()] + (CENTRE[sq] if piece.upper() in "NP" else 0)
            score += value if _white(piece) else -value
        return score if self.white_to_move else -score


def _ordered(board: Board, moves: list[Move]) -> list[Move]:
    def key(m: Move) -> int:
        victim = board.squares[m.end]
        return -(VALUES[victim.upper()] if victim else 0) - (900 if m.promotion == "Q" else 0)

    return sorted(moves, key=key)


def _search(board: Board, depth: int, alpha: int, beta: int) -> int:
    moves = board.legal_moves()
    if not moves:
        return -MATE - depth if board.in_check() else 0
    if depth == 0:
        return board.evaluate()
    for move in _ordered(board, moves):
        after = board.copy()
        after._apply(move)
        score = -_search(after, depth - 1, -beta, -alpha)
        if score >= beta:
            return beta
        alpha = max(alpha, score)
    return alpha


LEVELS = {"easy": (1, 60), "normal": (2, 8), "hard": (3, 0)}


def best_move(board: Board, level: str = "normal", rng: random.Random | None = None) -> Move:
    """Her move: a short search, with a little noise on the easier levels."""
    depth, noise = LEVELS.get(level, LEVELS["normal"])
    rng = rng or random.Random()
    best: tuple[int, Move] | None = None
    for move in _ordered(board, board.legal_moves()):
        after = board.copy()
        after._apply(move)
        score = -_search(after, depth - 1, -MATE * 2, MATE * 2) + (
            rng.randint(-noise, noise) if noise else 0
        )
        if best is None or score > best[0]:
            best = (score, move)
    if best is None:
        raise ValueError("no legal moves")
    return best[1]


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
