# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Seats at a table for several players (SDK 1.20), for games with friends.

A plugin app offered with `ctx.add_app(..., guests=True)` (SDK 1.19) gets
calls from the owner's own app and from friends' apps; Core stamps each with
`request["from"]`. `Table` keeps who sits where, so every game plugin does
it the same way:

- the owner sits as `"owner"`, and the owner's companion (the character
  active on this Core) as `"her"`, played by the plugin itself;
- a friend sits as `"guest:<n>"`, and, when they came with their own
  companion, that companion as `"guest:<n>:companion"`. The friend's app
  plays that seat: it asks the same plugin on the friend's own Core
  (`aiko.home`) what the companion does, and passes it on here.

`controls(caller, seat)` says whether a call may act for a seat, and
`mine(caller)` which seats' hidden cards the caller may see. Nothing here
talks to Core: the table lives in the plugin's memory, one game at a time.

Core also tells a plugin, in `request["from"]["companion"]` on the owner's
own calls, who the active companion is: `{"name", "gender", "body"}`. A page
at a friend's table reads it through `aiko.home({...})` to seat the friend's
companion under her own name.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

OWNER = "owner"
HER = "her"
COMPANION_SUFFIX = ":companion"


@dataclass
class Seat:
    """One place at the table."""

    id: str
    name: str
    # "person" or "companion".
    kind: str
    # The player whose calls act for this seat: the person, or the person who brought the companion.
    by: str
    # Her look on the table: False for a character with no body (an orb).
    body: bool = True
    gender: str = "female"

    @property
    def companion(self) -> bool:
        return self.kind == "companion"

    def view(self) -> dict:
        return asdict(self)


def caller_id(request: dict) -> str:
    """Who sent a page call: "owner" or "guest:<n>" (as Core stamped it)."""
    sender = request.get("from") if isinstance(request.get("from"), dict) else {}
    found = str(sender.get("id") or "")
    return found or OWNER


def companion_of(request: dict) -> dict:
    """The active companion on the Core that took this call (owner's calls only), or {}."""
    sender = request.get("from") if isinstance(request.get("from"), dict) else {}
    found = sender.get("companion")
    return dict(found) if isinstance(found, dict) else {}


def _clean(name: object, fallback: str) -> str:
    text = "".join(ch for ch in str(name or "") if ch.isprintable()).strip()
    return text[:30] or fallback


class Table:
    """Who sits at one game: people and companions, in seating order."""

    def __init__(self, max_seats: int = 6) -> None:
        self.max_seats = max_seats
        self.seats: list[Seat] = []

    # ---- sitting down and leaving --------------------------------------------

    def sit(
        self,
        request: dict,
        *,
        name: str = "",
        companion: dict | None = None,
    ) -> list[Seat]:
        """Seat the caller, and their companion when `companion` is given.

        The owner's companion is the one on this Core (`companion_of`); a
        friend's is the one their app names (`{"name", "gender", "body"}` read
        from their own Core). Sitting again changes nothing but the names, and
        brings or sends away the companion. Returns the caller's seats.
        """
        who = caller_id(request)
        sender = request.get("from") if isinstance(request.get("from"), dict) else {}
        person_name = _clean(name or sender.get("name"), "Host" if who == OWNER else "Guest")
        mine = self._find(who)
        if mine is None:
            if len(self.seats) >= self.max_seats:
                return []
            mine = Seat(who, person_name, "person", who)
            self.seats.append(mine)
        else:
            mine.name = person_name
        partner_id = HER if who == OWNER else who + COMPANION_SUFFIX
        partner = self._find(partner_id)
        if companion is None:
            if partner is not None:
                self.seats.remove(partner)
        else:
            look = dict(companion)
            if partner is None and len(self.seats) < self.max_seats:
                partner = Seat(partner_id, "", "companion", who)
                # She sits next to the person who brought her.
                self.seats.insert(self.seats.index(mine) + 1, partner)
            if partner is not None:
                partner.name = _clean(look.get("name"), "Aiko")
                partner.body = look.get("body") is not False
                partner.gender = "male" if look.get("gender") == "male" else "female"
        return [s for s in self.seats if s.by == who]

    def leave(self, request: dict) -> None:
        """The caller and their companion get up."""
        who = caller_id(request)
        self.seats = [s for s in self.seats if s.by != who]

    def clear(self) -> None:
        self.seats = []

    # ---- who may do what -----------------------------------------------------

    def _find(self, seat_id: str) -> Seat | None:
        return next((s for s in self.seats if s.id == seat_id), None)

    def seat(self, seat_id: str) -> Seat | None:
        return self._find(seat_id)

    def controls(self, request: dict, seat_id: str) -> bool:
        """Whether this call may act for that seat.

        The owner's companion is played by the plugin on this Core, so no page
        acts for `"her"`.
        """
        seat = self._find(seat_id)
        if seat is None or seat.id == HER:
            return False
        return seat.by == caller_id(request)

    def mine(self, request: dict) -> set[str]:
        """The seats whose hidden cards this caller may see."""
        who = caller_id(request)
        return {s.id for s in self.seats if s.by == who and s.id != HER}

    def ids(self) -> list[str]:
        return [s.id for s in self.seats]

    def view(self) -> list[dict]:
        return [s.view() for s in self.seats]


def two_sides(seats: list[Seat]) -> list[list[str]]:
    """Seats split into sides for a game of two sides (SDK 1.22).

    Each person with the companion they brought is one side; the owner
    sitting alone with her plays against her. More than two people give
    more than two sides, which a two-sided game refuses to start.
    """
    groups: dict[str, list[str]] = {}
    for s in seats:
        groups.setdefault(s.by, []).append(s.id)
    teams = list(groups.values())
    if len(teams) == 1 and len(teams[0]) == 2:
        return [[teams[0][0]], [teams[0][1]]]
    return teams
