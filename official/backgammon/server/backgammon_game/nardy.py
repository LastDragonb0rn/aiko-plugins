"""Long nardy (длинные нарды), the backgammon of the post-Soviet world.

Two sides, 15 checkers each, all starting on their own "head". Both move
the same way round the board, each along its own track: track position 0
is the head, 18-23 the home, and a checker leaves the board past 23. Side
0's track position t is board point t; side 1's is board point t + 12.

- No hitting: a point with even one of the other side's checkers is shut.
- One checker leaves the head per turn; on the very first turn a 6-6, 4-4
  or 3-3 may take two (one cannot go further, as the other side's head
  shuts the way).
- A double is played four times. As many dice as possible must be used;
  when only one can, the larger one if it can.
- Six of one's own points in a row are allowed only with at least one
  of the other side's checkers ahead of them.
- Bearing off starts once all 15 are home: a die takes a checker off its
  exact point, or off a nearer point when none stand further back.
- The first to bear off all 15 wins; with the other side having borne off
  none, that is a «марс» (double win).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

POINTS = 24
CHECKERS = 15
HOME = 18
OFF = 24
BIG_DOUBLES = {6, 4, 3}


def board_point(side: int, track: int) -> int:
    return (track + 12 * side) % POINTS


def track_of(side: int, point: int) -> int:
    return (point - 12 * side) % POINTS


@dataclass
class Step:
    """One checker moved by one die: track positions, `to` = 24 for off the board."""

    frm: int
    to: int
    die: int

    def key(self) -> tuple[int, int]:
        return (self.frm, self.die)


@dataclass
class Position:
    # checkers[side][track] = how many of that side's checkers stand there
    checkers: list[list[int]] = field(default_factory=lambda: [[CHECKERS] + [0] * 23, [CHECKERS] + [0] * 23])
    off: list[int] = field(default_factory=lambda: [0, 0])

    def copy(self) -> "Position":
        return Position([list(c) for c in self.checkers], list(self.off))

    def owner(self, point: int) -> int:
        for side in (0, 1):
            if self.checkers[side][track_of(side, point)]:
                return side
        return -1

    def all_home(self, side: int) -> bool:
        return sum(self.checkers[side][HOME:]) + self.off[side] == CHECKERS

    def prime_ok(self, side: int) -> bool:
        """No six of this side's points in a row with none of the other side's checkers ahead."""
        other = 1 - side
        mine = self.checkers[side]
        run = 0
        for t in range(POINTS):
            run = run + 1 if mine[t] else 0
            if run >= 6:
                # The other side's track positions of these six points; ahead = further along its track.
                last = max(track_of(other, board_point(side, x)) for x in range(t - 5, t + 1))
                wraps = any(track_of(other, board_point(side, x)) == 0 for x in range(t - 4, t + 1))
                ahead = False if wraps else any(self.checkers[other][u] for u in range(last + 1, POINTS))
                if not ahead:
                    return False
        return True


def single_steps(pos: Position, side: int, die: int, head_left: int) -> list[Step]:
    out: list[Step] = []
    mine = pos.checkers[side]
    home = pos.all_home(side)
    for t in range(POINTS):
        if not mine[t] or (t == 0 and head_left <= 0):
            continue
        to = t + die
        if to < POINTS:
            if pos.owner(board_point(side, to)) == 1 - side:
                continue
            out.append(Step(t, to, die))
        elif home:
            exact = to == POINTS
            # A nearer checker comes off only when none stand further back in the home.
            further = any(mine[x] for x in range(HOME, t))
            if exact or not further:
                out.append(Step(t, OFF, die))
    return out


def apply(pos: Position, side: int, step: Step) -> Position:
    nxt = pos.copy()
    nxt.checkers[side][step.frm] -= 1
    if step.to == OFF:
        nxt.off[side] += 1
    else:
        nxt.checkers[side][step.to] += 1
    return nxt


def sequences(pos: Position, side: int, dice: list[int], head_left: int) -> list[list[Step]]:
    """Every way to play these dice (in any order for two different dice), longest only."""
    found: list[list[Step]] = []

    def walk(p: Position, left: list[int], heads: int, done: list[Step]) -> None:
        moved = False
        for die in sorted(set(left), reverse=True):
            for step in single_steps(p, side, die, heads):
                nxt = apply(p, side, step)
                if not nxt.prime_ok(side):
                    continue
                moved = True
                rest = list(left)
                rest.remove(die)
                walk(nxt, rest, heads - (step.frm == 0), done + [step])
        if not moved:
            found.append(done)

    walk(pos, list(dice), head_left, [])
    longest = max(len(s) for s in found)
    best = [s for s in found if len(s) == longest]
    if longest == 1 and len(set(dice)) == 2:
        top = max(s[0].die for s in best)
        best = [s for s in best if s[0].die == top]
    return best


class Nardy:
    """A game between two sides; each side may be one seat or a team taking turns."""

    def __init__(self, sides: list[list[str]], rng: random.Random) -> None:
        if len(sides) != 2 or not all(sides):
            raise ValueError("nardy is two sides")
        self.sides = [list(s) for s in sides]
        self.rng = rng
        self.pos = Position()
        self.turns = [0, 0]
        self.shooter = [0, 0]
        self.winner = -1
        self.mars = False
        # Who starts: the higher die, as players roll for it.
        while True:
            a, b = rng.randint(1, 6), rng.randint(1, 6)
            if a != b:
                break
        self.first_roll = [a, b]
        self.turn = 0 if a > b else 1
        self._roll()

    def _roll(self) -> None:
        a, b = self.rng.randint(1, 6), self.rng.randint(1, 6)
        self.rolled = [a, b]
        self.dice = [a] * 4 if a == b else [a, b]
        first = self.turns[self.turn] == 0
        self.head_left = 2 if first and a == b and a in BIG_DOUBLES else 1
        self.plans = sequences(self.pos, self.turn, self.dice, self.head_left)
        self.moved: list[dict] = []
        if not self.plans or not self.plans[0]:
            # Nothing can move: the turn passes at once (shown as the last roll).
            self.blocked = True
        else:
            self.blocked = False

    @property
    def over(self) -> bool:
        return self.winner >= 0

    def side_of(self, seat: str) -> int:
        return next((i for i, m in enumerate(self.sides) if seat in m), -1)

    def player(self) -> str:
        members = self.sides[self.turn]
        return members[self.shooter[self.turn] % len(members)]

    def waiting(self) -> list[str]:
        return [] if self.over else [self.player()]

    def legal(self, seat: str) -> dict:
        if seat not in self.waiting():
            return {}
        if self.blocked:
            return {"pass": True}
        firsts = {}
        for plan in self.plans:
            if plan:
                s = plan[0]
                firsts[s.key()] = s
        moves = [
            {"at": board_point(self.turn, s.frm), "to": "off" if s.to == OFF else board_point(self.turn, s.to), "die": s.die}
            for s in firsts.values()
        ]
        return {"move": sorted(moves, key=lambda m: (m["at"], m["die"]))}

    def act(self, seat: str, move: dict) -> None:
        if seat not in self.waiting():
            raise ValueError("not your move")
        if self.blocked:
            if move.get("action") != "pass":
                raise ValueError("no move is possible; pass")
            self._end_turn()
            return
        if move.get("action") != "move":
            raise ValueError("move a checker")
        try:
            frm = track_of(self.turn, int(move["at"]))
            die = int(move["die"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("move a checker") from None
        plans = [p for p in self.plans if p and p[0].key() == (frm, die)]
        if not plans:
            raise ValueError("that move is not allowed")
        step = plans[0][0]
        self.pos = apply(self.pos, self.turn, step)
        self.dice.remove(die)
        if step.frm == 0:
            self.head_left -= 1
        self.moved.append({"at": board_point(self.turn, step.frm), "to": "off" if step.to == OFF else board_point(self.turn, step.to), "die": die})
        self.plans = [p[1:] for p in plans]
        if self.pos.off[self.turn] == CHECKERS:
            self.winner = self.turn
            self.mars = self.pos.off[1 - self.turn] == 0
            return
        if not self.dice or not any(self.plans) or all(not p for p in self.plans):
            self._end_turn()

    def _end_turn(self) -> None:
        self.last = {"side": self.turn, "rolled": self.rolled, "moved": self.moved}
        self.turns[self.turn] += 1
        self.shooter[self.turn] += 1
        self.turn = 1 - self.turn
        self._roll()

    def view(self, mine: set[str]) -> dict:
        board = []
        for p in range(POINTS):
            owner = self.pos.owner(p)
            board.append([owner, self.pos.checkers[owner][track_of(owner, p)] if owner >= 0 else 0])
        return {
            "sides": self.sides,
            "board": board,
            "off": self.pos.off,
            "turn": self.turn,
            "rolled": self.rolled,
            "dice": self.dice,
            "head_left": self.head_left,
            "moved": self.moved,
            "last": getattr(self, "last", {}),
            "pips": [sum((POINTS - t) * n for t, n in enumerate(self.pos.checkers[s])) for s in (0, 1)],
            "winner": self.winner,
            "mars": self.mars,
        }
