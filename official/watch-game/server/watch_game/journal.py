"""The journal of matches: one short record for each, by game (cases WG17-WG20).

Core says when a match is over and what was read of it (`ctx.on_match`); the
names of what is written down come from the game's own pack. Only text is kept,
in `ctx.data_dir/matches/journal.json`, and the person can correct or delete
any of it.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from aiko.sdk import Match

PAGE = 20
MAX_TEXT = 200


class Journal:
    """The person's matches, oldest first."""

    def __init__(self, folder: Path):
        self._file = folder / "journal.json"
        self._matches = self._load()
        # Grows with every change: the page then reads the list again.
        self.version = 0

    def _load(self) -> list[dict[str, Any]]:
        try:
            saved = json.loads(self._file.read_text(encoding="utf-8"))
            matches = saved["matches"]
            if not isinstance(matches, list):
                raise ValueError("no list")
        except FileNotFoundError:
            return []
        except (ValueError, KeyError, TypeError):
            # Never written over: somebody may still save what is in it.
            self._file.replace(self._file.with_name(f"journal-broken-{int(time.time())}.json"))
            return []
        return matches

    def _save(self, matches: list[dict[str, Any]]) -> None:
        self._file.parent.mkdir(parents=True, exist_ok=True)
        new = self._file.with_suffix(".new")
        new.write_text(json.dumps({"matches": matches}, ensure_ascii=False), encoding="utf-8")
        new.replace(self._file)
        self._matches = matches
        self.version += 1

    def add(self, match: Match) -> dict[str, Any]:
        """Write a finished match down."""
        kept = {
            "id": max((m["id"] for m in self._matches), default=0) + 1,
            "game": match.game,
            "ended": round(match.ended or time.time()),
            "minutes": match.minutes,
            "result": match.result[:MAX_TEXT],
            "fields": {name: text[:MAX_TEXT] for name, text in match.fields.items()},
        }
        self._save([*self._matches, kept])
        return kept

    def games(self) -> dict[str, int]:
        """How many matches of each game there are, the last played first."""
        found: dict[str, int] = {}
        for match in reversed(self._matches):
            found[match["game"]] = found.get(match["game"], 0) + 1
        return found

    def last(self, game: str = "", most: int = PAGE, skip: int = 0) -> list[dict[str, Any]]:
        """The last matches, of one game or of all, the newest first; `skip` of them left out."""
        wanted = game.strip().casefold()
        found = [m for m in self._matches if not wanted or m["game"].casefold() == wanted]
        return found[::-1][max(0, skip) :][: max(0, most)]

    def _find(self, match_id: int) -> dict[str, Any]:
        found = self._matches[-1:] if not match_id else self._matches
        for match in found:
            if not match_id or match["id"] == match_id:
                return match
        raise ValueError("no such match")

    def correct(self, match_id: int, field: str, value: str) -> dict[str, Any]:
        """Change one thing in a match (0 is the last one); an empty value clears it.

        Raises:
            ValueError: No such match, or no field named.
        """
        match, name = self._find(match_id), field.strip().lower()[:30]
        text = value.strip()[:MAX_TEXT]
        if not name:
            raise ValueError("no field named")
        if name == "result":
            new = {**match, "result": text}
        else:
            fields = {k: v for k, v in match["fields"].items() if k != name}
            new = {**match, "fields": {**fields, name: text} if text else fields}
        self._save([new if m is match else m for m in self._matches])
        return new

    def forget(self, match_id: int) -> dict[str, Any]:
        """Delete one match (0 is the last one). Raises `ValueError` when it is not there."""
        match = self._find(match_id)
        self._save([m for m in self._matches if m is not match])
        return match

    def forget_game(self, game: str) -> int:
        """Delete every match of a game; how many there were."""
        left = [m for m in self._matches if m["game"] != game]
        gone = len(self._matches) - len(left)
        if gone:
            self._save(left)
        return gone
