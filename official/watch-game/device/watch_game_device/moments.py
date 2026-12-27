"""When something happened in a game, told from its pictures alone.

No model and no knowledge of any game: every picture becomes a small grey one
(96x54) and is compared with the one before. Two things are worth a look:

- `calm`: the picture was moving much more than it does in this game, and has
  settled. The quiet right after a fight is when a word helps most;
- `screen`: another screen came and stayed (a menu, a map, a result).

What "much" means is this game's own: the middle and the spread of the last
minute. A slow strategy game and a shooter each have their own measure.
"""

from __future__ import annotations

import io
from collections import deque
from dataclasses import dataclass

import numpy as np
from PIL import Image

SMALL = (96, 54)
# The last minute is what this game is usually like.
USUAL_S = 60.0
# Nothing is said about a game watched for less than this.
LEARN_S = 10.0
# How far above the usual the movement of a storm is, in spreads, and the least
# rise that counts at all (levels of grey, 0-255).
STORM_SPREADS = 4.0
STORM_LEAST = 4.0
STORM_S = 3.0
CALM_S = 1.5
# A new screen: most of the picture changed at once and stays so.
CUT = 28.0
STAYS_S = 1.5
# The least pause between two moments.
PAUSE_S = 15.0


@dataclass(frozen=True)
class Moment:
    kind: str  # "calm" or "screen"
    at: float


def small(jpeg: bytes) -> np.ndarray:
    """The picture as 96x54 levels of grey."""
    image = Image.open(io.BytesIO(jpeg))
    image.draft("L", (SMALL[0] * 2, SMALL[1] * 2))
    return np.asarray(image.convert("L").resize(SMALL), dtype=np.int16)


def difference(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(a - b).mean())


class Moments:
    """Feed it every picture; it answers with a `Moment` when there is one."""

    def __init__(self) -> None:
        self._last: np.ndarray | None = None
        self._moves: deque[tuple[float, float]] = deque()
        self._storm_since: float | None = None
        self._calm_since: float | None = None
        # The picture before a cut, and when the cut was.
        self._before_cut: tuple[np.ndarray, float] | None = None
        self._told_at = float("-inf")

    def see(self, picture: np.ndarray, at: float) -> Moment | None:
        """Take the next picture.

        Args:
            picture: It, made `small`.
            at: When it was taken, in seconds of any clock.
        """
        last, self._last = self._last, picture
        if last is None:
            return None
        move = difference(picture, last)
        while self._moves and self._moves[0][0] < at - USUAL_S:
            self._moves.popleft()
        moves = np.array([m for _, m in self._moves]) if self._moves else np.zeros(1)
        known = bool(self._moves) and at - self._moves[0][0] >= LEARN_S
        if move < CUT:  # a cut is one picture, not how the game moves
            self._moves.append((at, move))
        kind = self._new_screen(picture, last, move, at) or self._after_storm(move, moves, at)
        if kind is None or not known or at - self._told_at < PAUSE_S:
            return None
        self._told_at = at
        return Moment(kind, at)

    def _new_screen(self, picture, last, move: float, at: float) -> str | None:
        if move >= CUT and self._before_cut is None:
            self._before_cut = (last, at)
            return None
        if self._before_cut is None:
            return None
        before, cut_at = self._before_cut
        if difference(picture, before) < CUT:
            self._before_cut = None  # a flash, or it came back
        elif move >= CUT:
            self._before_cut = (before, at)  # still changing
        elif at - cut_at >= STAYS_S:
            self._before_cut = None
            self._storm_since = self._calm_since = None
            return "screen"
        return None

    def _after_storm(self, move: float, moves: np.ndarray, at: float) -> str | None:
        usual = float(np.median(moves))
        spread = float(np.median(np.abs(moves - usual)))
        storm = usual + max(STORM_LEAST, STORM_SPREADS * spread)
        if move >= storm:
            self._storm_since = at if self._storm_since is None else self._storm_since
            self._calm_since = None
            return None
        if self._storm_since is None:
            return None
        if move > usual + (storm - usual) / 2:
            self._calm_since = None
            return None
        self._calm_since = at if self._calm_since is None else self._calm_since
        if at - self._calm_since < CALM_S:
            return None
        lasted = self._calm_since - self._storm_since
        self._storm_since = self._calm_since = None
        return "calm" if lasted >= STORM_S else None
