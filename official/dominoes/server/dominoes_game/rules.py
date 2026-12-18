"""Draw dominoes with a double-six set, two to four players, each for themself.

Each player gets seven tiles when two play, five when three or four do; the
rest is the boneyard. The lowest double starts (1:1 first, 0:0 after 6:6);
with no double in any hand, the highest tile does. A tile goes on either
end of the line with a matching number. A player with nothing to put draws
from the boneyard, one tile at a time, and passes once it is empty. The
first to play out every tile wins the round; when nobody can move, the
lowest count of pips in hand wins (equal lowest: those players share it).
The winner scores the pips left in everyone else's hands.
"""

from __future__ import annotations

import random

Tile = tuple[int, int]

FULL_SET: list[Tile] = [(a, b) for a in range(7) for b in range(a, 7)]
# Which double starts: 1:1 first, 0:0 last.
DOUBLE_ORDER = [1, 2, 3, 4, 5, 6, 0]


def tile(value: object) -> Tile:
    """A tile from a page's [a, b], smaller number first."""
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("a tile is two numbers")
    a, b = (int(v) for v in value)
    if not (0 <= a <= 6 and 0 <= b <= 6):
        raise ValueError("a tile's numbers are 0 to 6")
    return (a, b) if a <= b else (b, a)


def pips(tiles: list[Tile]) -> int:
    return sum(a + b for a, b in tiles)


class Dominoes:
    def __init__(self, seats: list[str], rng: random.Random | None = None) -> None:
        if not 2 <= len(seats) <= 4:
            raise ValueError("dominoes is for two to four players")
        self.seats = list(seats)
        rng = rng or random.Random()
        tiles = FULL_SET[:]
        rng.shuffle(tiles)
        size = 7 if len(seats) == 2 else 5
        self.hands: dict[str, list[Tile]] = {s: sorted(tiles[i * size : (i + 1) * size]) for i, s in enumerate(seats)}
        self.boneyard: list[Tile] = tiles[len(seats) * size :]
        # The line, each tile turned so it matches the next: chain[i][1] == chain[i + 1][0].
        self.chain: list[Tile] = []
        self.first: Tile | None = None
        # How many tiles went on the left: the opening tile is chain[origin].
        self.origin = 0
        self.turn = 0
        self.passes = 0
        self.moves = 0
        self.last: dict = {}
        self.over = False
        self.winners: list[str] = []
        self.how = ""
        self._opening()

    def _opening(self) -> None:
        for d in DOUBLE_ORDER:
            for i, s in enumerate(self.seats):
                if (d, d) in self.hands[s]:
                    self.turn, self.first = i, (d, d)
                    return
        best = max(((a + b, b, i, (a, b)) for i, s in enumerate(self.seats) for a, b in self.hands[s]))
        self.turn, self.first = best[2], best[3]

    # ---- what is on the table -----------------------------------------------------------

    @property
    def seat(self) -> str:
        return self.seats[self.turn]

    def ends(self) -> tuple[int, int] | None:
        return (self.chain[0][0], self.chain[-1][1]) if self.chain else None

    def places(self, seat: str) -> list[dict]:
        """Every tile of this seat that may go down now, and on which end."""
        ends = self.ends()
        out: list[dict] = []
        for t in self.hands[seat]:
            if ends is None:
                if t == self.first:
                    out.append({"tile": list(t), "end": "right"})
                continue
            left, right = ends
            if left in t:
                out.append({"tile": list(t), "end": "left"})
            if right in t and not (left == right and left in t):
                out.append({"tile": list(t), "end": "right"})
        return out

    def waiting(self) -> list[str]:
        return [] if self.over else [self.seat]

    def legal(self, seat: str) -> dict:
        if self.over or seat != self.seat:
            return {}
        places = self.places(seat)
        if places:
            return {"place": places}
        return {"draw": True} if self.boneyard else {"pass": True}

    # ---- moves --------------------------------------------------------------------------

    def act(self, seat: str, move: dict) -> None:
        legal = self.legal(seat)
        if not legal:
            raise ValueError("not your turn")
        action = move.get("action")
        if action == "place" and "place" in legal:
            t, end = tile(move.get("tile")), move.get("end", "right")
            if {"tile": list(t), "end": end} not in legal["place"]:
                raise ValueError("that tile does not go there")
            self._place(seat, t, end)
        elif action == "draw" and legal.get("draw"):
            got = self.boneyard.pop()
            self.hands[seat].append(got)
            self.hands[seat].sort()
            self.last = {"seat": seat, "action": "draw", "n": self.moves + 1}
            self.moves += 1
            return  # the same player goes on
        elif action == "pass" and legal.get("pass"):
            self.passes += 1
            self.last = {"seat": seat, "action": "pass", "n": self.moves + 1}
            self.moves += 1
            if self.passes >= len(self.seats):
                self._end_blocked()
            else:
                self.turn = (self.turn + 1) % len(self.seats)
            return
        else:
            raise ValueError("that move is not allowed now")

    def _place(self, seat: str, t: Tile, end: str) -> None:
        self.hands[seat].remove(t)
        a, b = t
        if not self.chain:
            self.chain = [t]
        elif end == "left":
            left = self.chain[0][0]
            self.chain.insert(0, (a, b) if b == left else (b, a))
            self.origin += 1
        else:
            right = self.chain[-1][1]
            self.chain.append((a, b) if a == right else (b, a))
        self.passes = 0
        self.moves += 1
        self.last = {"seat": seat, "action": "place", "tile": list(t), "end": end, "n": self.moves}
        if not self.hands[seat]:
            self.over, self.winners, self.how = True, [seat], "out"
            return
        self.turn = (self.turn + 1) % len(self.seats)

    def _end_blocked(self) -> None:
        low = min(pips(h) for h in self.hands.values())
        self.over, self.how = True, "blocked"
        self.winners = [s for s in self.seats if pips(self.hands[s]) == low]

    # ---- the result ---------------------------------------------------------------------

    def points(self) -> int:
        """What the winner scores: the pips in every other hand (shared winners score nothing)."""
        if not self.over or len(self.winners) != 1:
            return 0
        return sum(pips(h) for s, h in self.hands.items() if s not in self.winners)

    def view(self, mine: set[str]) -> dict:
        shown = self.seats if self.over else [s for s in self.seats if s in mine]
        return {
            "order": self.seats,
            "chain": [list(t) for t in self.chain],
            "ends": list(self.ends()) if self.chain else None,
            "origin": self.origin,
            "first": list(self.first) if self.first and not self.chain else None,
            "hands": {s: [list(t) for t in self.hands[s]] for s in shown},
            "counts": {s: len(self.hands[s]) for s in self.seats},
            "boneyard": len(self.boneyard),
            "turn": self.seat,
            "last": dict(self.last),
            "over": self.over,
            "winners": list(self.winners),
            "how": self.how,
            "pips": {s: pips(self.hands[s]) for s in self.seats} if self.over else {},
            "points": self.points(),
        }
