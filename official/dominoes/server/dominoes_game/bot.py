"""Her dominoes: get rid of heavy tiles and doubles, keep numbers she can follow."""

from __future__ import annotations

import random


def tile_name(t: list[int] | tuple[int, int]) -> str:
    return f"{t[0]}:{t[1]}"


def _score(hand: list[list[int]], ends: list[int] | None, place: dict) -> float:
    a, b = place["tile"]
    score = a + b + (4 if a == b else 0)
    if ends is None:
        return score
    left, right = ends
    # The number this tile leaves open on its end.
    matched = left if place["end"] == "left" else right
    open_end = b if a == matched else a
    other_end = right if place["end"] == "left" else left
    rest = [t for t in hand if sorted(t) != sorted(place["tile"])]
    score += 2 * sum(1 for t in rest if open_end in t or other_end in t)
    return score


def dominoes_move(view: dict, seat: str, legal: dict, rng: random.Random | None = None) -> dict | None:
    rng = rng or random.Random()
    places = legal.get("place") or []
    if places:
        hand = (view.get("hands") or {}).get(seat, [])
        ends = view.get("ends")
        scored = sorted(places, key=lambda p: _score(hand, ends, p), reverse=True)
        pick = scored[0] if rng.random() < 0.9 or len(scored) == 1 else scored[1]
        return {"action": "place", "tile": pick["tile"], "end": pick["end"]}
    if legal.get("draw"):
        return {"action": "draw"}
    if legal.get("pass"):
        return {"action": "pass"}
    return None
