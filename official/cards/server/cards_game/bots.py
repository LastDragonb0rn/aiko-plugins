"""How a companion plays: hold'em by a quick estimate of her chances, durak by habit.

Both bots read only what her seat may see (the game's `view` for her seat),
so a companion never knows another player's cards. They return one move as
the page or the plugin passes it to the game: `{"action": ..., ...}`.
"""

from __future__ import annotations

import random

from .deck import deck, rank, suit
from .holdem import best_hand

# ---- hold'em ----------------------------------------------------------------


def equity(hole: list[str], board: list[str], opponents: int, rng: random.Random, tries: int = 300) -> float:
    """Her share of the pot against `opponents` random hands, by simulation."""
    if len(hole) != 2:
        return 0.0
    seen = set(hole) | set(board)
    rest = [c for c in deck("2") if c not in seen]
    wins = 0.0
    for _ in range(tries):
        rng.shuffle(rest)
        k = 0
        others = []
        for _o in range(max(1, opponents)):
            others.append(rest[k : k + 2])
            k += 2
        full = board + rest[k : k + 5 - len(board)]
        mine = best_hand(hole + full)[0]
        best_other = max(best_hand(o + full)[0] for o in others)
        if mine > best_other:
            wins += 1
        elif mine == best_other:
            wins += 0.5
    return wins / tries


def holdem_move(view: dict, seat: str, legal: dict, rng: random.Random | None = None) -> dict:
    """Fold, check, call or raise for `seat`, from what it can see."""
    rng = rng or random.Random()
    me = next(p for p in view["players"] if p["seat"] == seat)
    opponents = sum(1 for p in view["players"] if p["seat"] != seat and not p["folded"] and p["cards"])
    eq = equity(me["cards"], view["board"], opponents, rng)
    owe = legal.get("call", 0)
    pot = view["pot"]
    odds = owe / (pot + owe) if owe else 0.0
    bluff = rng.random() < 0.08
    if "raise" in legal and (eq > 0.62 or (bluff and not owe)):
        low, high = legal["raise"]
        target = low + int((high - low) * min(1.0, max(0.0, (eq - 0.55) * 1.5)))
        if eq > 0.85 and rng.random() < 0.3:
            target = high
        return {"action": "raise", "amount": max(low, min(high, target))}
    if legal.get("check"):
        return {"action": "check"}
    if eq >= odds * 1.1 or (owe <= view["blinds"][1] and eq > 0.25):
        return {"action": "call"}
    return {"action": "fold"}


# ---- durak --------------------------------------------------------------------


def durak_move(view: dict, seat: str, legal: dict, rng: random.Random | None = None) -> dict:
    """Lay, beat, throw in, take or pass for `seat`."""
    rng = rng or random.Random()
    trump = view["trump"]

    def cost(card: str) -> tuple[int, int]:
        # Trumps are dear, then high cards.
        return (suit(card) == trump, rank(card))

    if "defend" in legal:
        options = legal["defend"]
        open_pairs = [i for i, pair in enumerate(view["table"]) if not pair["defend"]]
        if all(str(i) in options for i in open_pairs):
            i = open_pairs[0]
            card = min(options[str(i)], key=cost)
            # Late in the game, or cheap to beat: beat it. Early with only trumps: sometimes take.
            if suit(card) == trump and rank(card) >= 12 and view["deck"] > 6 and rng.random() < 0.5:
                return {"action": "take"}
            return {"action": "defend", "card": card, "target": i}
        return {"action": "take"}
    if "attack" in legal:
        cards = sorted(legal["attack"], key=cost)
        card = cards[0]
        if not view["table"]:
            return {"action": "attack", "card": card}
        # Throw in only cheap cards while the deck is still thick; at the end, anything.
        if suit(card) != trump and (rank(card) <= 10 or view["deck"] == 0):
            return {"action": "attack", "card": card}
    if legal.get("pass"):
        return {"action": "pass"}
    return {}
