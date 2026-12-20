"""Battleship rules: a 10x10 sea, the classic fleet, ships never touching.

Cells are (row, col), 0-9; on screen rows are 1-10 and columns А-К / A-J.
The fleet: one 4-deck ship, two 3-deck, three 2-deck, four 1-deck, placed
in straight lines with at least one free cell between any two ships, also
at the corners. A hit or a sunk ship gives the same side another shot; a
miss passes the turn. Cells around a sunk ship are marked as empty for
both sides, as players do on paper.
"""

from __future__ import annotations

import random

SIZE = 10
FLEET = (4, 3, 3, 2, 2, 2, 1, 1, 1, 1)

Cell = tuple[int, int]


def around(cells: list[Cell]) -> set[Cell]:
    """The cells touching these (sides and corners), on the board, not the cells themselves."""
    out: set[Cell] = set()
    for r, c in cells:
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                n = (r + dr, c + dc)
                if 0 <= n[0] < SIZE and 0 <= n[1] < SIZE:
                    out.add(n)
    return out - set(cells)


def place_fleet(rng: random.Random) -> list[list[Cell]]:
    """A random legal fleet."""
    while True:
        ships: list[list[Cell]] = []
        taken: set[Cell] = set()
        for length in FLEET:
            for _ in range(200):
                down = rng.random() < 0.5
                r = rng.randrange(SIZE - (length - 1 if down else 0))
                c = rng.randrange(SIZE - (0 if down else length - 1))
                cells = [(r + i, c) if down else (r, c + i) for i in range(length)]
                if any(x in taken for x in cells) or any(
                    x in taken for x in around(cells)
                ):
                    continue
                ships.append(cells)
                taken.update(cells)
                break
            else:
                break
        if len(ships) == len(FLEET):
            return ships


def fleet_problems(ships: list[list[Cell]]) -> str:
    """Why this fleet is not legal, or ""."""
    if sorted((len(s) for s in ships), reverse=True) != list(FLEET):
        return "the fleet must be 1x4, 2x3, 3x2, 4x1"
    taken: set[Cell] = set()
    for s in ships:
        if any(not (0 <= r < SIZE and 0 <= c < SIZE) for r, c in s):
            return "a ship is off the sea"
        rows = {r for r, _ in s}
        cols = {c for _, c in s}
        straight = (
            len(rows) == 1
            and sorted(c for _, c in s) == list(range(min(cols), min(cols) + len(s)))
        ) or (
            len(cols) == 1
            and sorted(r for r, _ in s) == list(range(min(rows), min(rows) + len(s)))
        )
        if not straight:
            return "a ship must be a straight line"
        if any(x in taken for x in s) or any(x in taken for x in around(s)):
            return "ships must not touch"
        taken.update(s)
    return ""


class Sea:
    """One side's sea: its ships and the shots fired at it."""

    def __init__(self, ships: list[list[Cell]]) -> None:
        self.ships = [list(s) for s in ships]
        self.shots: set[Cell] = set()
        self.cleared: set[Cell] = set()

    def ship_at(self, cell: Cell) -> list[Cell] | None:
        return next((s for s in self.ships if cell in s), None)

    def sunk(self, ship: list[Cell]) -> bool:
        return all(x in self.shots for x in ship)

    def lost(self) -> bool:
        return all(self.sunk(s) for s in self.ships)

    def fire(self, cell: Cell) -> str:
        """ "miss", "hit" or "sunk"; ValueError for a cell already known."""
        r, c = cell
        if not (0 <= r < SIZE and 0 <= c < SIZE):
            raise ValueError("that cell is off the sea")
        if cell in self.shots or cell in self.cleared:
            raise ValueError("that cell is already known")
        self.shots.add(cell)
        ship = self.ship_at(cell)
        if ship is None:
            return "miss"
        if self.sunk(ship):
            self.cleared |= around(ship) - self.shots
            return "sunk"
        return "hit"

    def seen(self, own: bool) -> dict:
        """The sea as drawn: own side sees its ships; the other side only what shots showed."""
        hits = [list(x) for x in sorted(self.shots) if self.ship_at(x)]
        misses = [list(x) for x in sorted(self.shots) if not self.ship_at(x)]
        sunk = [[list(x) for x in s] for s in self.ships if self.sunk(s)]
        out = {
            "hits": hits,
            "misses": misses,
            "cleared": [list(x) for x in sorted(self.cleared)],
            "sunk": sunk,
        }
        if own:
            out["ships"] = [[list(x) for x in s] for s in self.ships]
        out["left"] = sum(1 for s in self.ships if not self.sunk(s))
        return out


class Battle:
    """Two sides, each one or more seats that take the side's shots in turn."""

    def __init__(self, sides: list[list[str]], rng: random.Random) -> None:
        if len(sides) != 2 or not all(sides):
            raise ValueError("Battleship is two sides")
        self.sides = [list(s) for s in sides]
        self.seas = [Sea(place_fleet(rng)), Sea(place_fleet(rng))]
        self.turn = 0
        # Who of each side shoots next.
        self.shooter = [0, 0]
        self.ready = [False, False]
        self.winner = -1
        self.last: dict = {}

    def side_of(self, seat: str) -> int:
        for i, members in enumerate(self.sides):
            if seat in members:
                return i
        return -1

    @property
    def started(self) -> bool:
        return all(self.ready)

    @property
    def over(self) -> bool:
        return self.winner >= 0

    def waiting(self) -> list[str]:
        if self.over:
            return []
        if not self.started:
            # Each side's first seat sets the ships or says ready.
            return [self.sides[i][0] for i in (0, 1) if not self.ready[i]]
        return [
            self.sides[self.turn][self.shooter[self.turn] % len(self.sides[self.turn])]
        ]

    def legal(self, seat: str) -> dict:
        if seat not in self.waiting():
            return {}
        if not self.started:
            return {"shuffle": True, "ready": True}
        sea = self.seas[1 - self.turn]
        known = sea.shots | sea.cleared
        return {
            "fire": [
                [r, c] for r in range(SIZE) for c in range(SIZE) if (r, c) not in known
            ]
        }

    def act(self, seat: str, move: dict, rng: random.Random) -> str:
        side = self.side_of(seat)
        if seat not in self.waiting():
            raise ValueError("not your move")
        action = move.get("action")
        if not self.started:
            if action == "shuffle":
                self.seas[side] = Sea(place_fleet(rng))
                return "shuffled"
            if action == "ready":
                self.ready[side] = True
                return "ready"
            raise ValueError("set your ships first")
        if action != "fire":
            raise ValueError("fire at a cell")
        try:
            cell = (int(move["cell"][0]), int(move["cell"][1]))
        except (KeyError, TypeError, ValueError, IndexError):
            raise ValueError("fire at a cell") from None
        result = self.seas[1 - side].fire(cell)
        self.last = {"seat": seat, "side": side, "cell": list(cell), "result": result}
        # Teammates take turns shot by shot.
        self.shooter[side] += 1
        if self.seas[1 - side].lost():
            self.winner = side
        elif result == "miss":
            self.turn = 1 - side
        return result

    def standing(self, side: int) -> dict:
        """How a side's fleet stands, as both sides know it: ships afloat, decks not yet hit."""
        sea = self.seas[side]
        hit = sum(1 for x in sea.shots if sea.ship_at(x))
        wounded = sum(
            1 for s in sea.ships if not sea.sunk(s) and any(x in sea.shots for x in s)
        )
        return {
            "afloat": sum(1 for s in sea.ships if not sea.sunk(s)),
            "ships": len(sea.ships),
            "decks_left": sum(FLEET) - hit,
            "decks": sum(FLEET),
            "wounded": wounded,
        }

    def lead(self, side: int) -> float:
        """Who is ahead for `side`, -1 (all but lost) to 1 (all but won): decks left on each side."""
        if self.over:
            return 1.0 if self.winner == side else -1.0
        mine = self.standing(side)["decks_left"]
        theirs = self.standing(1 - side)["decks_left"]
        return round((mine - theirs) / sum(FLEET), 3)

    def view(self, mine: set[str]) -> dict:
        my_sides = {self.side_of(s) for s in mine} - {-1}
        # The game is over: both fleets are shown.
        return {
            "sides": self.sides,
            "seas": [self.seas[i].seen(i in my_sides or self.over) for i in (0, 1)],
            "ready": self.ready,
            "turn": self.turn,
            "last": self.last,
            "winner": self.winner,
            "standing": [self.standing(0), self.standing(1)],
            "lead": [self.lead(0), self.lead(1)],
        }
