"""No-limit Texas hold'em for 2-10 seats, play chips only.

One `Holdem` is one game: stacks carry from hand to hand until one player
holds every chip. A hand runs preflop, flop, turn, river and showdown; an
all-in player is carried to the end and side pots are split by what each
put in. Seats are ids (`aiko.sdk.Table`); the engine knows nothing else
about who sits there.
"""

from __future__ import annotations

import itertools
import random
from collections import Counter
from dataclasses import dataclass, field

from .deck import rank, shuffled, suit

START_STACK = 1000
SMALL_BLIND = 10
BIG_BLIND = 20
STREETS = ("preflop", "flop", "turn", "river")

HAND_NAMES = (
    "high card",
    "pair",
    "two pair",
    "three of a kind",
    "straight",
    "flush",
    "full house",
    "four of a kind",
    "straight flush",
)


# ---- hand strength ----------------------------------------------------------


def score5(cards: list[str]) -> tuple:
    """A comparable score of five cards: bigger is better."""
    ranks = sorted((rank(c) for c in cards), reverse=True)
    counts = Counter(ranks)
    by_count = sorted(counts.items(), key=lambda rc: (rc[1], rc[0]), reverse=True)
    flush = len({suit(c) for c in cards}) == 1
    distinct = sorted(set(ranks), reverse=True)
    straight_high = 0
    if len(distinct) == 5:
        if distinct[0] - distinct[4] == 4:
            straight_high = distinct[0]
        elif distinct == [14, 5, 4, 3, 2]:
            straight_high = 5  # the wheel: A-2-3-4-5
    if straight_high and flush:
        return (8, straight_high)
    if by_count[0][1] == 4:
        return (7, by_count[0][0], by_count[1][0])
    if by_count[0][1] == 3 and by_count[1][1] == 2:
        return (6, by_count[0][0], by_count[1][0])
    if flush:
        return (5, *ranks)
    if straight_high:
        return (4, straight_high)
    if by_count[0][1] == 3:
        return (3, by_count[0][0], *[r for r, _ in by_count[1:]])
    if by_count[0][1] == 2 and by_count[1][1] == 2:
        return (2, by_count[0][0], by_count[1][0], by_count[2][0])
    if by_count[0][1] == 2:
        return (1, by_count[0][0], *[r for r, _ in by_count[1:]])
    return (0, *ranks)


def best_hand(cards: list[str]) -> tuple[tuple, list[str]]:
    """The best five of up to seven cards, and its score."""
    best: tuple = ()
    chosen: list[str] = []
    for five in itertools.combinations(cards, 5):
        score = score5(list(five))
        if score > best:
            best, chosen = score, list(five)
    return best, chosen


def hand_name(score: tuple) -> str:
    return HAND_NAMES[score[0]] if score else ""


# ---- the game -----------------------------------------------------------------


@dataclass
class Player:
    seat: str
    stack: int = START_STACK
    cards: list[str] = field(default_factory=list)
    bet: int = 0  # put in on this street
    put_in: int = 0  # put in this hand
    folded: bool = False
    all_in: bool = False
    acted: bool = False

    @property
    def in_hand(self) -> bool:
        return bool(self.cards) and not self.folded


class Holdem:
    def __init__(self, seats: list[str], rng: random.Random | None = None) -> None:
        if len(seats) < 2:
            raise ValueError("hold'em needs two players or more")
        self.rng = rng or random.Random()
        self.players = [Player(s) for s in seats]
        self.dealer = -1
        self.board: list[str] = []
        self.deck: list[str] = []
        self.street = ""
        self.turn = -1
        self.raise_size = BIG_BLIND
        self.current_bet = 0
        self.hand_no = 0
        self.log: list[dict] = []
        self.last_result: dict = {}

    # -- seats --

    def player(self, seat: str) -> Player | None:
        return next((p for p in self.players if p.seat == seat), None)

    def _index(self, seat: str) -> int:
        return next(i for i, p in enumerate(self.players) if p.seat == seat)

    def _next(self, i: int, pred) -> int:
        n = len(self.players)
        for step in range(1, n + 1):
            j = (i + step) % n
            if pred(self.players[j]):
                return j
        return -1

    @property
    def alive(self) -> list[Player]:
        """Players who still have chips (or are in the current hand)."""
        return [p for p in self.players if p.stack > 0 or p.in_hand]

    @property
    def winner(self) -> str:
        """The seat holding every chip once only one is left, else ''."""
        left = [p for p in self.players if p.stack > 0]
        return left[0].seat if len(left) == 1 and not self.in_progress else ""

    @property
    def in_progress(self) -> bool:
        return self.street != "" and self.street != "showdown"

    # -- a hand --

    def deal(self) -> None:
        """Start the next hand: move the button, post blinds, deal two cards each."""
        if self.in_progress:
            raise ValueError("a hand is still being played")
        seated = [p for p in self.players if p.stack > 0]
        if len(seated) < 2:
            raise ValueError("the game is over")
        self.hand_no += 1
        self.deck = shuffled("2", self.rng)
        self.board = []
        self.last_result = {}
        for p in self.players:
            p.cards, p.bet, p.put_in, p.folded, p.all_in, p.acted = [], 0, 0, False, False, False
        self.dealer = self._next(self.dealer, lambda p: p.stack > 0)
        if len(seated) == 2:
            # Heads up the button posts the small blind and acts first preflop.
            sb = self.dealer
        else:
            sb = self._next(self.dealer, lambda p: p.stack > 0)
        bb = self._next(sb, lambda p: p.stack > 0)
        for _ in range(2):
            for p in seated:
                p.cards.append(self.deck.pop())
        self.street = "preflop"
        self.current_bet = 0
        self._post(self.players[sb], SMALL_BLIND)
        self._post(self.players[bb], BIG_BLIND)
        self.current_bet = max(p.bet for p in self.players)
        self.raise_size = BIG_BLIND
        self.turn = self._next(bb, lambda p: p.in_hand and not p.all_in)
        self.log = [{"hand": self.hand_no, "dealer": self.players[self.dealer].seat}]
        self._settle_if_done()

    def _post(self, p: Player, amount: int) -> None:
        amount = min(amount, p.stack)
        p.stack -= amount
        p.bet += amount
        p.put_in += amount
        if p.stack == 0:
            p.all_in = True

    def to_act(self) -> str:
        return self.players[self.turn].seat if self.in_progress and self.turn >= 0 else ""

    def legal(self, seat: str) -> dict:
        """What the seat to act may do: fold, check or call (how much), raise (from, to)."""
        if self.to_act() != seat:
            return {}
        p = self.player(seat)
        assert p is not None
        owe = self.current_bet - p.bet
        out: dict = {"fold": owe > 0}
        if owe == 0:
            out["check"] = True
        else:
            out["call"] = min(owe, p.stack)
        most = p.bet + p.stack
        least = self.current_bet + self.raise_size
        # After a short all-in, a player who already acted may only call or fold.
        if most > self.current_bet and not p.acted:
            out["raise"] = [min(least, most), most]
        return out

    def act(self, seat: str, action: str, amount: int = 0) -> None:
        """`action`: fold, check, call, raise (to `amount`, the street total) or allin."""
        legal = self.legal(seat)
        if not legal:
            raise ValueError("not your turn")
        p = self.player(seat)
        assert p is not None
        if action == "allin":
            action, amount = "raise", p.bet + p.stack
            if amount <= self.current_bet:
                action = "call"
        if action == "fold":
            if not legal.get("fold"):
                action = "check"
            else:
                p.folded = True
        if action == "check":
            if not legal.get("check"):
                raise ValueError("you cannot check: there is a bet to call")
        elif action == "call":
            if "call" not in legal:
                raise ValueError("nothing to call")
            self._post(p, legal["call"])
        elif action == "raise":
            if "raise" not in legal:
                raise ValueError("you cannot raise")
            low, high = legal["raise"]
            amount = max(low, min(int(amount), high))
            added = amount - p.bet
            raised_by = amount - self.current_bet
            self._post(p, added)
            if raised_by >= self.raise_size:
                self.raise_size = raised_by
                for other in self.players:
                    if other is not p:
                        other.acted = False
            self.current_bet = max(self.current_bet, p.bet)
        elif action != "fold":
            raise ValueError(f"unknown action {action}")
        p.acted = True
        self.log.append({"seat": seat, "action": action, "bet": p.bet, "street": self.street})
        self._advance()

    def _advance(self) -> None:
        if self._settle_if_done():
            return
        nxt = self._next(self.turn, lambda q: q.in_hand and not q.all_in)
        self.turn = nxt
        if self._round_over():
            self._next_street()

    def _round_over(self) -> bool:
        live = [p for p in self.players if p.in_hand and not p.all_in]
        return all(p.acted and p.bet == self.current_bet for p in live)

    def _settle_if_done(self) -> bool:
        in_hand = [p for p in self.players if p.in_hand]
        if len(in_hand) == 1:
            self._showdown()
            return True
        live = [p for p in in_hand if not p.all_in]
        if len(live) <= 1 and all(p.bet >= self.current_bet or p.all_in for p in in_hand):
            # Nobody left to bet against: run the board out.
            if len(live) == 0 or live[0].bet >= self.current_bet:
                while len(self.board) < 5:
                    self.board.append(self.deck.pop())
                self._showdown()
                return True
        return False

    def _next_street(self) -> None:
        for p in self.players:
            p.bet, p.acted = 0, False
        self.current_bet = 0
        self.raise_size = BIG_BLIND
        i = STREETS.index(self.street)
        if i == len(STREETS) - 1:
            self._showdown()
            return
        self.street = STREETS[i + 1]
        self.board += [self.deck.pop() for _ in range(3 if self.street == "flop" else 1)]
        self.turn = self._next(self.dealer, lambda q: q.in_hand and not q.all_in)
        if self._settle_if_done():
            return
        if self.turn < 0:
            self._next_street()

    def _showdown(self) -> None:
        in_hand = [p for p in self.players if p.in_hand]
        scores = {p.seat: best_hand(p.cards + self.board)[0] for p in in_hand} if len(self.board) == 5 else {}
        won: dict[str, int] = {}
        # Side pots, from the smallest stake up.
        levels = sorted({p.put_in for p in self.players if p.put_in > 0})
        floor = 0
        for level in levels:
            pot = sum(min(p.put_in, level) - min(p.put_in, floor) for p in self.players)
            eligible = [p for p in in_hand if p.put_in >= level]
            floor = level
            if not pot:
                continue
            if not eligible:
                # Everyone who put this much folded: it goes to the best still in.
                eligible = in_hand
            if len(eligible) == 1 or not scores:
                winners = [eligible[0]] if len(eligible) == 1 else eligible
            else:
                top = max(scores[p.seat] for p in eligible)
                winners = [p for p in eligible if scores[p.seat] == top]
            share, odd = divmod(pot, len(winners))
            for k, w in enumerate(winners):
                won[w.seat] = won.get(w.seat, 0) + share + (1 if k < odd else 0)
        for seat, chips in won.items():
            self.player(seat).stack += chips  # type: ignore[union-attr]
        shown = {p.seat: p.cards for p in in_hand} if len(in_hand) > 1 else {}
        self.last_result = {
            "won": won,
            "shown": shown,
            "hands": {s: hand_name(sc) for s, sc in scores.items()},
            "board": list(self.board),
        }
        self.street = "showdown"
        self.turn = -1
        for p in self.players:
            p.bet = 0

    # -- what each seat sees --

    def pot(self) -> int:
        return sum(p.put_in for p in self.players)

    def view(self, mine: set[str]) -> dict:
        """The table as `mine` may see it: their own cards, everyone's cards at showdown."""
        shown = self.last_result.get("shown", {}) if self.street == "showdown" else {}
        return {
            "game": "holdem",
            "street": self.street,
            "hand": self.hand_no,
            "board": list(self.board),
            "pot": self.pot(),
            "to_call": self.current_bet,
            "dealer": self.players[self.dealer].seat if self.dealer >= 0 else "",
            "turn": self.to_act(),
            "players": [
                {
                    "seat": p.seat,
                    "stack": p.stack,
                    "bet": p.bet,
                    "folded": p.folded,
                    "all_in": p.all_in,
                    "cards": (p.cards if p.seat in mine or p.seat in shown else ["??"] * len(p.cards)),
                }
                for p in self.players
            ],
            "result": self.last_result,
            "winner": self.winner,
            "blinds": [SMALL_BLIND, BIG_BLIND],
        }
