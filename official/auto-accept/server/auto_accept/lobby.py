"""Noticing that a game left its lobby, for games with nothing to accept.

Apex Legends has no Accept button: after Ready the match starts by itself,
the lobby gives way to a loading screen and then to the choice of a legend.
So the lobby is remembered once it stands still, and a picture that is
mostly different, several looks in a row, means the match has begun. No
words are read, so the game's language does not matter. A menu opened in the
lobby looks the same to this: ask her after pressing Ready.

Which game is in front is told to Core only every few seconds, so for a
moment after a switch to another window its picture still counts as the
game's. That is why the lobby must be gone for `GONE_S`, longer than that.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from io import BytesIO

from PIL import Image

# The picture as a few big cells: small things that move do not count.
CELLS = (32, 18)
# How far one cell's colour must go to count as changed, 0 to 255.
CELL_CHANGE = 28
# The share of changed cells that makes it another scene.
SCENE_CHANGE = 0.45
# Looks in a row to know the lobby.
SETTLED = 4
# To believe that it is gone: this many looks in a row, over this many
# seconds. The PC's helper checks the game in front every 5 s.
GONE, GONE_S = 3, 8.0
# No cell brighter than this: a black picture, as a full-screen game gives
# when it does not let itself be captured.
BLACK = 6

Cells = list[tuple[int, int, int]]


def cells_of(jpeg: bytes) -> Cells:
    image = Image.open(BytesIO(jpeg)).convert("RGB").resize(CELLS, Image.Resampling.BOX)
    data = image.tobytes()
    return [(data[i], data[i + 1], data[i + 2]) for i in range(0, len(data), 3)]


def changed(a: Cells, b: Cells) -> float:
    """The share of cells that differ, 0 to 1."""
    far = sum(max(abs(p - q) for p, q in zip(x, y, strict=True)) > CELL_CHANGE for x, y in zip(a, b, strict=True))
    return far / len(a)


def is_black(cells: Cells) -> bool:
    return max(max(cell) for cell in cells) <= BLACK


class LobbyWatch:
    """Tells once when the lobby it got to know has given way to something else."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        # Black pictures in a row before any lobby was seen.
        self.black = 0
        self._gone_since = 0.0
        self._lobby: Cells | None = None
        self._still = 0
        self._gone = 0

    def pause(self) -> None:
        """Another window is in front: what was gone a moment ago was not the game."""
        self._gone = 0

    def look(self, jpeg: bytes) -> bool:
        now = cells_of(jpeg)
        if self._still < SETTLED and is_black(now):
            self.black += 1
            return False
        self.black = 0
        same = self._lobby is not None and changed(self._lobby, now) < SCENE_CHANGE
        if same:
            self._still += 1
            self._gone = 0
            self._lobby = now  # the light and the characters there move slowly
            return False
        if self._still < SETTLED:
            # Not known yet: start again from this picture.
            self._lobby, self._still = now, 1
            return False
        if not self._gone:
            self._gone_since = self._clock()
        self._gone += 1
        return self._gone >= GONE and self._clock() - self._gone_since >= GONE_S
