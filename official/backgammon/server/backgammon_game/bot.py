"""How a companion plays nardy: she weighs every way to play the roll and moves the first checker of the best."""

from __future__ import annotations

import random

from .nardy import HOME, POINTS, Position, apply, board_point, sequences, track_of


def score(pos: Position, side: int) -> float:
    mine = pos.checkers[side]
    pips = sum((POINTS - t) * n for t, n in enumerate(mine))
    points_held = sum(1 for t in range(1, POINTS) if mine[t])
    # Points held in the other side's way (its first half of the board) slow it down.
    in_the_way = sum(1 for t in range(6, 18) if mine[t])
    stacks = sum(max(0, n - 3) for n in mine[1:])
    home = sum(mine[HOME:])
    return -pips + 4 * points_held + 3 * in_the_way - 2 * stacks + 1.5 * home + 30 * pos.off[side]


def from_view(view: dict) -> tuple[Position, int, list[int], int]:
    pos = Position([[0] * POINTS, [0] * POINTS], list(view["off"]))
    for point, (owner, count) in enumerate(view["board"]):
        if owner >= 0:
            pos.checkers[owner][track_of(owner, point)] = count
    side = int(view["turn"])
    head_left = int(view.get("head_left", 1))
    return pos, side, list(view["dice"]), head_left


def nardy_move(view: dict, seat: str, legal: dict, rng: random.Random) -> dict | None:
    if legal.get("pass"):
        return {"action": "pass"}
    options = legal.get("move") or []
    if not options:
        return None
    try:
        pos, side, dice, head_left = from_view(view)
        plans = sequences(pos, side, dice, head_left)
    except (KeyError, TypeError, ValueError, IndexError):
        plans = []
    allowed = {(m["at"], m["die"]) for m in options}
    best, best_score = None, None
    for plan in plans:
        if not plan or (board_point(side, plan[0].frm), plan[0].die) not in allowed:
            continue
        end = pos
        for step in plan:
            end = apply(end, side, step)
        value = score(end, side) + rng.random() * 0.5
        if best_score is None or value > best_score:
            best, best_score = plan[0], value
    if best is None:
        pick = rng.choice(options)
        return {"action": "move", "at": pick["at"], "die": pick["die"]}
    return {"action": "move", "at": board_point(side, best.frm), "die": best.die}


def point_name(point: int | str) -> str:
    """Points as players count them, 1-24 from side 0's head."""
    return "off the board" if point == "off" else f"point {int(point) + 1}"
