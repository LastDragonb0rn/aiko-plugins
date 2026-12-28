"""Podkidnoy durak for 2-6 seats, the 36-card deck.

Six cards each; the last card of the deck lies face up and names trumps.
The player with the lowest trump attacks first. In each bout the attacker
lays a card; the defender beats it with a higher card of its suit or with a
trump. Everyone but the defender may then throw in more cards of ranks
already on the table, never more than six in a bout nor more than the
defender held when it began. A defender who cannot or will not beat takes
everything (the others may still throw in first) and loses the turn; a
bout fully beaten goes to the discard and the defender attacks next.
After each bout hands are refilled to six from the deck, the main
attacker first and the defender last. With the deck empty, players who run
out of cards are out; the last one left with cards is the durak.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .deck import rank, shuffled, suit

HAND = 6
MAX_BOUT = 6


@dataclass
class Pair:
    attack: str
    defend: str = ""


@dataclass
class DPlayer:
    seat: str
    hand: list[str] = field(default_factory=list)
    out: bool = False  # ran out of cards with the deck empty


class Durak:
    def __init__(self, seats: list[str], rng: random.Random | None = None) -> None:
        if not 2 <= len(seats) <= 6:
            raise ValueError("durak is for two to six players")
        self.rng = rng or random.Random()
        self.players = [DPlayer(s) for s in seats]
        self.deck = shuffled("6", self.rng)
        self.trump_card = self.deck[0]  # the bottom card, drawn last
        self.trump = suit(self.trump_card)
        self.table: list[Pair] = []
        self.discard: list[str] = []
        self.taking = False
        self.passed: set[str] = set()
        self.bout_limit = MAX_BOUT
        self.order: list[str] = []  # seats out, in the order they finished
        self.durak = ""
        self.over = False
        self.log: list[dict] = []
        # The bout that ended last, with its cards: a bout may end with the very
        # beat nobody can add to, and the page shows that beat before it goes.
        self.last_bout: dict | None = None
        for _ in range(HAND):
            for p in self.players:
                p.hand.append(self.deck.pop())
        self.attacker = self._first_attacker()
        self.defender = self._next_in(self.attacker)
        self._start_bout()

    # -- seats --

    def player(self, seat: str) -> DPlayer | None:
        return next((p for p in self.players if p.seat == seat), None)

    def _index(self, seat: str) -> int:
        return next(i for i, p in enumerate(self.players) if p.seat == seat)

    def _next_in(self, seat: str) -> str:
        i = self._index(seat)
        n = len(self.players)
        for step in range(1, n + 1):
            p = self.players[(i + step) % n]
            if not p.out:
                return p.seat
        return seat

    def _first_attacker(self) -> str:
        best: tuple[int, int] | None = None
        first = self.players[0].seat
        for i, p in enumerate(self.players):
            trumps = [rank(c) for c in p.hand if suit(c) == self.trump]
            if trumps and (best is None or min(trumps) < best[0]):
                best, first = (min(trumps), i), p.seat
        return first

    # -- rules --

    def beats(self, low: str, high: str) -> bool:
        """Whether `high` beats `low`."""
        if suit(high) == suit(low):
            return rank(high) > rank(low)
        return suit(high) == self.trump and suit(low) != self.trump

    def _ranks_on_table(self) -> set[str]:
        return {c[0] for pair in self.table for c in (pair.attack, pair.defend) if c}

    def _throwers(self) -> list[str]:
        """Who may add cards now: everyone in the game but the defender."""
        return [p.seat for p in self.players if not p.out and p.seat != self.defender]

    def can_throw(self, seat: str) -> bool:
        if self.over or seat == self.defender or seat not in self._throwers():
            return False
        if len(self.table) >= self.bout_limit:
            return False
        if not self.table:
            return seat == self.attacker
        return True

    def legal(self, seat: str) -> dict:
        """What `seat` may do now: cards to lay, cards to beat with, take, pass."""
        p = self.player(seat)
        if p is None or self.over or p.out:
            return {}
        out: dict = {}
        if seat == self.defender and not self.taking:
            open_pairs = [i for i, pair in enumerate(self.table) if not pair.defend]
            beat: dict[str, list[str]] = {}
            for i in open_pairs:
                cards = [c for c in p.hand if self.beats(self.table[i].attack, c)]
                if cards:
                    beat[str(i)] = cards
            if open_pairs:
                out["defend"] = beat
                out["take"] = True
        elif self.can_throw(seat):
            ranks = self._ranks_on_table()
            cards = [c for c in p.hand if not self.table or c[0] in ranks]
            if cards:
                out["attack"] = cards
            if self.table and seat not in self.passed and (self.taking or self._all_beaten()):
                out["pass"] = True
        elif seat != self.defender and self.table and seat not in self.passed and (self.taking or self._all_beaten()):
            out["pass"] = True
        return out

    def _all_beaten(self) -> bool:
        return bool(self.table) and all(pair.defend for pair in self.table)

    def waiting_for(self) -> list[str]:
        """Seats whose move the game waits on now."""
        if self.over:
            return []
        if not self.table:
            return [self.attacker]
        if not self.taking and not self._all_beaten():
            return [self.defender]
        # Only those who could still add a card; the rest have nothing to say.
        return [s for s in self._throwers() if s not in self.passed and self.legal(s).get("attack")]

    # -- moves --

    def act(self, seat: str, action: str, card: str = "", target: int = -1) -> None:
        legal = self.legal(seat)
        p = self.player(seat)
        if not legal or p is None:
            raise ValueError("not your move")
        if action == "attack":
            if card not in legal.get("attack", []):
                raise ValueError("that card cannot go on the table now")
            p.hand.remove(card)
            self.table.append(Pair(card))
            # A new card means everyone may think again before the bout ends.
            self.passed.clear()
        elif action == "defend":
            if target < 0:
                open_pairs = [i for i, pair in enumerate(self.table) if not pair.defend and self.beats(pair.attack, card)]
                target = open_pairs[0] if open_pairs else -1
            if card not in legal.get("defend", {}).get(str(target), []):
                raise ValueError("that card does not beat it")
            p.hand.remove(card)
            self.table[target].defend = card
            self.passed.clear()
        elif action == "take":
            if not legal.get("take"):
                raise ValueError("nothing to take")
            self.taking = True
            self.passed.clear()
        elif action == "pass":
            if not legal.get("pass"):
                raise ValueError("you cannot pass now")
            self.passed.add(seat)
        else:
            raise ValueError(f"unknown action {action}")
        self.log.append({"seat": seat, "action": action, "card": card})
        self._maybe_end_bout()

    def _maybe_end_bout(self) -> None:
        if not self.table:
            return
        everyone_passed = all(s in self.passed for s in self._throwers())
        room = len(self.table) < self.bout_limit and any(
            self.legal(s).get("attack") for s in self._throwers() if s not in self.passed
        )
        if self.taking and (everyone_passed or not room):
            self._end_bout(taken=True)
        elif self._all_beaten() and (everyone_passed or not room):
            self._end_bout(taken=False)
        elif self.player(self.defender) and not self.player(self.defender).hand and self._all_beaten():  # type: ignore[union-attr]
            self._end_bout(taken=False)

    def _end_bout(self, taken: bool) -> None:
        cards = [c for pair in self.table for c in (pair.attack, pair.defend) if c]
        self.last_bout = {
            "n": (self.last_bout or {}).get("n", 0) + 1,
            "by": self.defender,
            "how": "taken" if taken else "beaten",
            "table": self._pairs(),
        }
        defender = self.player(self.defender)
        assert defender is not None
        if taken:
            defender.hand += cards
        else:
            self.discard += cards
        self.log.append({"bout": "taken" if taken else "beaten", "by": self.defender})
        self.table = []
        self.taking = False
        self.passed = set()
        self._refill()
        self._mark_out()
        if self.over:
            return
        old_defender = self.defender
        if taken:
            self.attacker = self._next_in(old_defender)
        else:
            self.attacker = old_defender if not self.player(old_defender).out else self._next_in(old_defender)  # type: ignore[union-attr]
        self.defender = self._next_in(self.attacker)
        self._start_bout()

    def _pairs(self) -> list[dict]:
        return [{"attack": p.attack, "defend": p.defend} for p in self.table]

    def _refill(self) -> None:
        order = [self.attacker] + [s for s in self._throwers() if s != self.attacker] + [self.defender]
        for seat in order:
            p = self.player(seat)
            while p and len(p.hand) < HAND and self.deck:
                p.hand.append(self.deck.pop())

    def _mark_out(self) -> None:
        if self.deck:
            return
        for p in self.players:
            if not p.out and not p.hand:
                p.out = True
                self.order.append(p.seat)
        left = [p for p in self.players if not p.out]
        if len(left) <= 1:
            self.over = True
            self.durak = left[0].seat if left else ""

    def _start_bout(self) -> None:
        defender = self.player(self.defender)
        self.bout_limit = min(MAX_BOUT, len(defender.hand)) if defender else MAX_BOUT

    # -- what each seat sees --

    def view(self, mine: set[str]) -> dict:
        return {
            "game": "durak",
            "trump": self.trump,
            "trump_card": self.trump_card if self.deck else "",
            "deck": len(self.deck),
            "discard": len(self.discard),
            "attacker": self.attacker,
            "defender": self.defender,
            "taking": self.taking,
            "table": self._pairs(),
            "last_bout": self.last_bout,
            "limit": self.bout_limit,
            "waiting": self.waiting_for(),
            "passed": sorted(self.passed),
            "players": [
                {
                    "seat": p.seat,
                    "count": len(p.hand),
                    "out": p.out,
                    "cards": sorted(p.hand, key=lambda c: (suit(c) == self.trump, rank(c))) if p.seat in mine else [],
                }
                for p in self.players
            ],
            "over": self.over,
            "durak": self.durak,
            "finished": list(self.order),
        }
