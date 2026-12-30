"""What the kept matches show: counted here, never guessed by a model (WG26, WG27).

The names are those of the game's own pack (`# Record`): `place`, `map`,
`landing`, `squad`, `habit`, `own_kills`, `own_damage`. A game without them gets
no such facts. The texts are English notes for her; she says them her own way.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from statistics import mean, median
from typing import Any

# Fewer matches with a known place than this show nothing.
MIN_MATCHES = 10
# One landing or one character counts from so many matches, and so do the others.
MIN_LANDING = 3
MIN_CHARACTER = 4
# The usual places must be this far apart to be worth a word.
APART = 3
# A habit is brought up again within so many days.
HABIT_S = 4 * 24 * 3600.0
# A pause this long between two matches ends an evening.
PAUSE_S = 3 * 3600.0
MIN_EVENING = 2
# The evening is compared with no fewer matches than this before it.
MIN_BEFORE = 5
# No place of an evening among so many first ones: not a good one.
NEAR_TOP = 10

Matches = Sequence[Mapping[str, Any]]


def _text(match: Mapping[str, Any], field: str) -> str:
    return str(match["fields"].get(field) or "").strip()


def _number(match: Mapping[str, Any], field: str) -> int | None:
    found = re.search(r"\d+", _text(match, field))
    return int(found[0]) if found else None


def _places(matches: Iterable[Mapping[str, Any]]) -> list[int]:
    return [place for m in matches if (place := _number(m, "place"))]


def _usual(places: Sequence[int]) -> int:
    return round(median(places))


def _names(squad: str) -> list[str]:
    return [name.strip() for name in squad.split(",") if name.strip()]


def _landings(matches: Matches, where: str) -> list[str]:
    """The landing with the best places on this map, and the one with the worst."""
    by_name: dict[str, list[Mapping[str, Any]]] = {}
    for match in matches:
        if name := _text(match, "landing"):
            by_name.setdefault(name.casefold(), []).append(match)
    known = [m for same in by_name.values() for m in same]
    said: list[tuple[int, str]] = []
    for same in by_name.values():
        here = _places(same)
        others = _places(m for m in known if m not in same)
        if len(here) < MIN_LANDING or len(others) < MIN_LANDING:
            continue
        gap = _usual(others) - _usual(here)
        if abs(gap) >= APART:
            better = "better" if gap > 0 else "worse"
            said.append(
                (
                    gap,
                    f"- Where to land: at «{_text(same[-1], 'landing')}»{where} it goes {better}, usual place "
                    f"{_usual(here)} in {len(here)} matches, {_usual(others)} elsewhere.",
                )
            )
    said.sort(key=lambda one: one[0], reverse=True)
    best = [text for gap, text in said[:1] if gap > 0]
    return best + [text for gap, text in said[-1:] if gap < 0]


def _characters(matches: Matches, squad: str) -> list[str]:
    """Who of this squad the better matches were played with."""
    known = [m for m in matches if _text(m, "squad")]
    said = []
    for name in _names(squad):
        has = [name.casefold() in map(str.casefold, _names(_text(m, "squad"))) for m in known]
        here = _places(m for m, there in zip(known, has, strict=True) if there)
        others = _places(m for m, there in zip(known, has, strict=True) if not there)
        if min(len(here), len(others)) < MIN_CHARACTER:
            continue
        if _usual(others) - _usual(here) >= APART:
            said.append(
                f"- With «{name}» in the squad it goes better: usual place {_usual(here)} "
                f"in {len(here)} matches, {_usual(others)} without."
            )
    return said


def _habit(matches: Matches, now: float) -> list[str]:
    """The habit written down last, while it is still fresh."""
    for match in reversed(matches):
        if now - match["ended"] > HABIT_S:
            return []
        if habit := _text(match, "habit"):
            return [f"- Spoken of lately, as it was written down: {habit}."]
    return []


def shown(matches: Matches, known: Mapping[str, str], now: float | None = None) -> str:
    """What one game's matches, oldest first, show for a match that begins.

    Args:
        matches: The kept matches of this game.
        known: What is known of the new one: `map`, `squad`; without a map all count.
        now: Seconds since the epoch, for tests.

    Returns:
        A few lines, or "" when there is too little to go by.
    """
    now = time.time() if now is None else now
    habit = _habit(matches, now)
    if len(_places(matches)) < MIN_MATCHES:
        return "\n".join(habit)
    here = str(known.get("map") or "").strip()
    landed = bool(known.get("landing"))  # nothing to choose any more
    on_map = [m for m in matches if not here or _text(m, "map").casefold() == here.casefold()]
    where = f" on {here}" if here else ""
    lines = [] if landed else _landings(on_map, where)
    lines += _characters(matches, str(known.get("squad") or "")) + habit
    return "\n".join(lines)


def maps(matches: Matches) -> list[str]:
    """How the matches went on each map, for a question about them."""
    names = {_text(m, "map").casefold(): _text(m, "map") for m in matches if _text(m, "map")}
    said = []
    for key, name in names.items():
        places = _places(m for m in matches if _text(m, "map").casefold() == key)
        if len(places) >= MIN_LANDING:
            said.append(f"- {name}: usual place {_usual(places)} in {len(places)} matches.")
    return said


def evening(matches: Matches) -> tuple[Matches, Matches]:
    """The last matches played without a long pause between them, and all before."""
    start = max(len(matches) - 1, 0)
    while start and matches[start]["ended"] - matches[start - 1]["ended"] < PAUSE_S:
        start -= 1
    return matches[start:], matches[:start]


def _average(matches: Matches, field: str) -> tuple[float, int]:
    found = [n for m in matches if (n := _number(m, field)) is not None]
    return (mean(found), len(found)) if found else (0.0, 0)


def _against(now: float, before: float) -> str:
    """How tonight's number stands to the usual one, in a word: she garbled two numbers."""
    if now >= before * 1.25:
        return "more than usual"
    return "less than usual" if now <= before * 0.75 else "as usual"


def of_evening(matches: Matches) -> str:
    """The facts for a word about the evening, or "" after fewer than two matches.

    Judged here, in plain words: given bare places and averages, the model called
    18th, 15th and 20th «not bad» and a win «close to a win» (WG27).
    """
    tonight, before = evening(matches)
    if len(tonight) < MIN_EVENING:
        return ""
    lines = [f"- They played {len(tonight)} matches."]
    places = _places(tonight)
    if places:
        lines.append(
            f"- They finished, in this order: {', '.join(f'place {p}' for p in places)}. "
            "Place 1 is a win, a larger number is worse."
        )
        if wins := places.count(1):
            lines.append(f"- They WON {wins} of them. That is what to speak of.")
        elif min(places) > NEAR_TOP:
            lines.append("- It was a poor evening: never near the top.")
        earlier = _places(before)
        if len(earlier) >= MIN_BEFORE:
            gap = _usual(earlier) - _usual(places)
            how = "better than" if gap >= APART else "worse than" if gap <= -APART else "like"
            lines.append(f"- By places the evening was {how} their usual ones.")
    for field, name in (("own_kills", "kills"), ("own_damage", "damage")):
        value, count = _average(tonight, field)
        if not count:
            continue
        line = f"- Their own {name}: about {value:.0f} a match"
        was, much = _average(before, field)
        lines.append(f"{line}, {_against(value, was)}." if much >= MIN_BEFORE else f"{line}.")
    causes = [
        f"- What went wrong or came back: {text}."
        for match in tonight
        for field in ("cause", "habit")
        if (text := _text(match, field))
    ]
    if len(lines) == 1 and not causes:
        return ""
    advice = "nothing here shows what to change, so give no advice"
    if causes:
        advice = "add one thing to try next time, by what went wrong"
    return "\n".join([*lines, *causes, f"- {advice.capitalize()}."])


class Evening:
    """Waits for the game to be closed after an evening, and has one word said about it."""

    def __init__(self, clock: Callable[[], float]):
        self._clock = clock
        self._game = ""
        # Matches since the last such word: one more after it is no new evening.
        self._matches = 0
        self._away_since: float | None = None

    def played(self, game: str) -> None:
        self._matches = self._matches + 1 if game == self._game or not self._game else 1
        self._game, self._away_since = game, None

    def over(self, playing: bool, after_s: float) -> str:
        """The game whose evening has just ended, once; else "".

        Args:
            playing: Whether a game is still there.
            after_s: How long it has to be gone.
        """
        if self._matches < MIN_EVENING or playing:
            self._away_since = None
            return ""
        now = self._clock()
        if self._away_since is None:
            self._away_since = now
        if now - self._away_since < after_s:
            return ""
        self._matches, self._away_since = 0, None
        return self._game
