"""Playing cards as two-letter strings: rank then suit, "As", "Td", "6h".

Ranks 2-9, T (ten), J, Q, K, A; suits s (spades), h (hearts), d (diamonds),
c (clubs). Hold'em uses all 52, durak the 36 from six up.
"""

from __future__ import annotations

import random

RANKS = "23456789TJQKA"
SUITS = "shdc"


def rank(card: str) -> int:
    """2 for a two up to 14 for an ace."""
    return RANKS.index(card[0]) + 2


def suit(card: str) -> str:
    return card[1]


def deck(low: str = "2") -> list[str]:
    """Every card from rank `low` up, in a fixed order."""
    start = RANKS.index(low)
    return [r + s for s in SUITS for r in RANKS[start:]]


def shuffled(low: str = "2", rng: random.Random | None = None) -> list[str]:
    cards = deck(low)
    (rng or random).shuffle(cards)
    return cards


def is_card(text: object, low: str = "2") -> bool:
    return isinstance(text, str) and len(text) == 2 and text[0] in RANKS[RANKS.index(low):] and text[1] in SUITS
