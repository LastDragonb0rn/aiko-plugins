"""Finding the match-found Accept button on a screenshot.

CS2 and Dota 2 show a large green «ACCEPT» button in the middle of the
screen when a match is found. It is told from everything else by being one
solid block of saturated green, wider than tall, not tiny and not the whole
screen, near the middle. Standard library plus Pillow (which Core has).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from io import BytesIO

from PIL import Image

# The picture is shrunk to this width before looking: enough for a button.
WIDTH = 240
# Share of the picture the button covers, and its shape.
MIN_AREA, MAX_AREA = 0.003, 0.15
MIN_ASPECT, MAX_ASPECT = 1.5, 8.0
# How much of its bounding box is green (a button is a filled block).
MIN_FILL = 0.6
# Where its middle may be (fractions of the picture).
X_RANGE, Y_RANGE = (0.2, 0.8), (0.15, 0.9)


@dataclass(frozen=True)
class Spot:
    """Where the button is: its middle, as fractions of the picture."""

    x: float
    y: float
    area: float


def is_green(r: int, g: int, b: int) -> bool:
    return g >= 100 and g - max(r, b) >= 40


def find_accept(jpeg: bytes) -> Spot | None:
    """The Accept button on this picture, or None."""
    image = Image.open(BytesIO(jpeg)).convert("RGB")
    if image.width > WIDTH:
        image = image.resize((WIDTH, max(1, round(image.height * WIDTH / image.width))))
    w, h = image.size
    data = image.load()
    green = [[is_green(*data[x, y]) for x in range(w)] for y in range(h)]
    seen = [[False] * w for _ in range(h)]
    best: Spot | None = None
    for y0 in range(h):
        for x0 in range(w):
            if not green[y0][x0] or seen[y0][x0]:
                continue
            # One block of green pixels, flood-filled.
            count, left, right, top, bottom = 0, x0, x0, y0, y0
            queue = deque([(x0, y0)])
            seen[y0][x0] = True
            while queue:
                x, y = queue.popleft()
                count += 1
                left, right, top, bottom = min(left, x), max(right, x), min(top, y), max(bottom, y)
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < w and 0 <= ny < h and green[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        queue.append((nx, ny))
            box_w, box_h = right - left + 1, bottom - top + 1
            area = count / (w * h)
            cx, cy = (left + right + 1) / 2 / w, (top + bottom + 1) / 2 / h
            if not MIN_AREA <= area <= MAX_AREA:
                continue
            if not MIN_ASPECT <= box_w / box_h <= MAX_ASPECT:
                continue
            if count / (box_w * box_h) < MIN_FILL:
                continue
            if not (X_RANGE[0] <= cx <= X_RANGE[1] and Y_RANGE[0] <= cy <= Y_RANGE[1]):
                continue
            if best is None or area > best.area:
                best = Spot(cx, cy, area)
    return best


def same_place(a: Spot, b: Spot, tolerance: float = 0.04) -> bool:
    return abs(a.x - b.x) <= tolerance and abs(a.y - b.y) <= tolerance
