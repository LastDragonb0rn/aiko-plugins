"""How a companion fires: hunt along a hit ship, otherwise search on a checkerboard, longest ships first."""

from __future__ import annotations

import random

from .fleet import SIZE, around


def fire_move(view: dict, seat: str, legal: dict, rng: random.Random) -> dict | None:
    if legal.get("ready"):
        return {"action": "ready"}
    open_cells = {tuple(c) for c in legal.get("fire", [])}
    if not open_cells:
        return None
    side = next(i for i, members in enumerate(view["sides"]) if seat in members)
    sea = view["seas"][1 - side]
    sunk_cells = {tuple(c) for s in sea.get("sunk", []) for c in s}
    hits = [tuple(h) for h in sea.get("hits", []) if tuple(h) not in sunk_cells]
    if hits:
        # A wounded ship: keep to its line once two of its decks are known.
        rows = {r for r, _ in hits}
        cols = {c for _, c in hits}
        tries: list[tuple[int, int]] = []
        if len(hits) > 1 and len(rows) == 1:
            r = hits[0][0]
            tries = [(r, min(cols) - 1), (r, max(cols) + 1)]
        elif len(hits) > 1 and len(cols) == 1:
            c = hits[0][1]
            tries = [(min(rows) - 1, c), (max(rows) + 1, c)]
        else:
            for r, c in hits:
                tries += [(r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)]
        tries = [t for t in tries if t in open_cells]
        if tries:
            return {"action": "fire", "cell": list(rng.choice(tries))}
    # Cells next to a sunk ship are already cleared; search the checkerboard first.
    blocked = around(list(sunk_cells))
    parity = [c for c in open_cells if (c[0] + c[1]) % 2 == 0 and c not in blocked]
    pool = parity or [c for c in open_cells if c not in blocked] or list(open_cells)
    return {"action": "fire", "cell": list(rng.choice(sorted(pool)))}


def cell_name(cell: list[int]) -> str:
    """ "Д5" as players say it: column letter (Russian board) and row number."""
    letters = "АБВГДЕЖЗИК"
    r, c = cell
    return f"{letters[c]}{r + 1}" if 0 <= c < SIZE else "?"
