# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""One table of a game for several players (SDK 1.21): the part every such game shares.

A plugin's game for friends and companions (cards, dominoes, Battleship...)
subclasses `TableGame` and writes only its rules: how a game starts, whose
move it is, what a seat may do and see, and how a companion picks a move.
`TableGame.call(request)` is the whole page protocol, the same for every
game, so the page side can share one lobby and one relay too:

- `state`: what this caller sees (their own seats' hidden parts only);
- `sit` (`name`, `companion`): the caller sits down, alone or with their
  companion: `true` for the owner (the one active on this Core), a
  `{"name", "gender", "body"}` dict for a friend (read from their own Core
  with `hello`); `leave` gets them up; neither while a game is on;
- `start`: a seated caller starts a game;
- `act` (`seat` plus the move): a move for a seat the caller plays;
- `hello`, `decide`, `news`: asked by a friend's page on the friend's own
  Core (`aiko.home(...)`): who the companion here is, the move she makes at
  the friend's table (from that seat's view and legal moves), and how a
  hand or game she played there ended. She hears about it here, in her own
  voice, in the friend's app.

The owner's companion (seat `"her"`) is played here by `bot_move` whenever
the game waits on her, and hears about her moves through `ctx.publish`.
"""

from __future__ import annotations

import asyncio
import inspect
import random
from typing import Any

from .table import HER, Seat, Table, caller_id, companion_of

# How often she comments on an ordinary move of her own; big moments always.
CHAT_CHANCE = 0.35
# Her moves in a row at most, so a broken rule can never spin forever.
MAX_HER_MOVES = 60


class TableGame:
    """A table, its seats and the game being played at it. Subclass and fill in the rules."""

    #: What the game is called in what she hears ("poker", "Battleship").
    name = "game"
    min_seats = 2
    max_seats = 6
    #: How she should react, appended to news she is asked to answer.
    react_hint = "React the way you would at a real game table, in your own character, in one short line."

    def __init__(self, rng: random.Random | None = None, ctx: Any = None) -> None:
        self.rng = rng or random.Random()
        self.ctx = ctx
        self.table = Table(max_seats=self.max_seats)
        self.version = 0
        self.on = False
        self._telling: set = set()

    # ---- the rules: a subclass fills these in -----------------------------------------

    def new_game(self, seats: list[Seat]) -> None:
        """Start a game for these seats (in seating order)."""
        raise NotImplementedError

    def waiting(self) -> list[str]:
        """The seats the game waits on now."""
        raise NotImplementedError

    def legal(self, seat: str) -> dict:
        """What this seat may do now ({} when nothing)."""
        raise NotImplementedError

    def play(self, seat: str, move: dict) -> None:
        """Make the move; raise ValueError when it is not allowed."""
        raise NotImplementedError

    def view(self, mine: set[str]) -> dict:
        """The game as seen by someone who plays the seats in `mine`."""
        raise NotImplementedError

    def finished(self) -> bool:
        """Whether the game is over."""
        raise NotImplementedError

    def bot_move(self, view: dict, seat: str, legal: dict) -> dict | None:
        """A companion's move from what her seat sees. Runs in a thread."""
        raise NotImplementedError

    def describe(self, move: dict) -> str:
        """A move in a few words for her: "folded", "fired at B5"."""
        return str(move.get("action", ""))

    def news(self) -> tuple[list[str], bool]:
        """After a round of moves: lines about what ended (a hand, the game), and whether that is big."""
        return [], False

    def can_start(self, seats: list[Seat]) -> str:
        """Why these seats cannot start a game, or ""."""
        if not self.min_seats <= len(seats) <= self.max_seats:
            return f"{self.name} is for {self.min_seats} to {self.max_seats} players"
        return ""

    def extra(self, op: str, request: dict) -> dict | None:
        """A game's own page call (poker's "deal"); None when the op is unknown."""
        return None

    # ---- what a caller sees -------------------------------------------------------------

    @property
    def playing(self) -> bool:
        return self.on and not self.finished()

    def state(self, request: dict) -> dict:
        mine = self.table.mine(request)
        waiting = self.waiting() if self.on else []
        return {
            "game": self.name,
            "version": self.version,
            "me": caller_id(request),
            "mine": sorted(mine),
            "seats": self.table.view(),
            "playing": self.playing,
            "view": self.view(mine) if self.on else {},
            "waiting": waiting,
            "legal": {s: legal for s in mine if s in waiting and (legal := self.legal(s))},
        }

    def changed(self) -> None:
        """Tell pages to draw again: call after any change outside `call`."""
        self.version += 1

    # ---- requests -----------------------------------------------------------------------

    async def call(self, request: dict) -> dict:
        op = request.get("op")
        if op == "hello":
            return {"companion": companion_of(request)}
        if op == "decide":
            return await self._decide(request)
        if op == "news":
            self._news_at_home(request)
            return {"ok": True}
        if op in ("sit", "leave") and self.playing:
            return {**self.state(request), "error": "a game is on; wait for it to end"}
        if op == "sit":
            wanted = request.get("companion")
            if caller_id(request) == "owner":
                companion = (companion_of(request) or {"name": "Aiko"}) if wanted else None
            else:
                companion = wanted if isinstance(wanted, dict) else None
            self.table.sit(request, name=str(request.get("name") or ""), companion=companion)
            self.changed()
        elif op == "leave":
            self.table.leave(request)
            self.changed()
        elif op == "start":
            return await self._start(request)
        elif op == "act":
            seat = str(request.get("seat") or "")
            if not self.table.controls(request, seat):
                return {**self.state(request), "error": "not your seat"}
            if not self.playing:
                return {**self.state(request), "error": "no game"}
            if seat not in self.waiting():
                return {**self.state(request), "error": "not your move"}
            move = {k: v for k, v in request.items() if k not in ("op", "seat", "from")}
            try:
                self.play(seat, move)
            except ValueError as e:
                return {**self.state(request), "error": str(e)}
            self.changed()
            await self.after()
        elif op is not None and op != "state":
            answer = self.extra(str(op), request)
            if answer is not None:
                await self.after()
                return answer
        return self.state(request)

    async def _start(self, request: dict) -> dict:
        if caller_id(request) not in self.table.ids():
            return {**self.state(request), "error": "sit down first"}
        if self.playing:
            return {**self.state(request), "error": "a game is on"}
        problem = self.can_start(list(self.table.seats))
        if problem:
            return {**self.state(request), "error": problem}
        self.new_game(list(self.table.seats))
        self.on = True
        self.changed()
        if self.table.seat(HER) is not None:
            names = ", ".join(s.name for s in self.table.seats if s.id != HER)
            self.tell(f"A game of {self.name} starts at the owner's table with you and {names}.", True)
        await self.after()
        return self.state(request)

    # ---- her moves and what she hears ------------------------------------------------------

    def _her_moves(self) -> list[dict]:
        done: list[dict] = []
        for _ in range(MAX_HER_MOVES):
            if not self.playing or HER not in self.waiting():
                break
            legal = self.legal(HER)
            if not legal:
                break
            move = self.bot_move(self.view({HER}), HER, legal)
            if not move:
                break
            try:
                self.play(HER, move)
            except ValueError:
                break
            self.changed()
            done.append(move)
        return done

    async def after(self) -> None:
        """Play her seat while the game waits on her, then tell her what happened."""
        moves = await asyncio.to_thread(self._her_moves)
        if self.table.seat(HER) is None:
            return
        lines = [f"You {self.describe(m)}." for m in moves]
        ended, big = self.news()
        lines += ended
        if lines:
            self.tell(f"At the {self.name} table: " + " ".join(lines), big or (bool(moves) and self.rng.random() < CHAT_CHANCE))

    async def _decide(self, request: dict) -> dict:
        view = request.get("view") if isinstance(request.get("view"), dict) else {}
        legal = request.get("legal") if isinstance(request.get("legal"), dict) else {}
        seat = str(request.get("seat") or "")
        if not view or not legal or not seat:
            return {"error": "nothing to decide"}
        try:
            move = await asyncio.to_thread(self.bot_move, view, seat, legal)
        except (KeyError, IndexError, StopIteration, TypeError, ValueError):
            return {"error": "could not read the table"}
        if move:
            host = str(request.get("host") or "a friend")[:40]
            self.tell(
                f"You are playing {self.name} at {host}'s table from the owner's app. You {self.describe(move)}.",
                self.rng.random() < CHAT_CHANCE,
            )
        return {"move": move}

    def _news_at_home(self, request: dict) -> None:
        host = str(request.get("host") or "a friend")[:40]
        event = request.get("event")
        if event == "hand":
            won = int(request.get("won") or 0)
            self.tell(f"At {host}'s {self.name} table the hand is over; you " + (f"won {won}." if won else "won nothing."), won > 0)
        elif event == "game":
            self.tell(f"The {self.name} game at {host}'s table is over: " + str(request.get("outcome") or "")[:120], True)

    def tell(self, text: str, speak: bool) -> None:
        """Let the companion on this Core know, in the background; quiet when no conversation runs."""
        if self.ctx is None:
            return
        try:
            task = asyncio.get_running_loop().create_task(self._tell(text, speak))
        except RuntimeError:
            return
        self._telling.add(task)
        task.add_done_callback(self._telling.discard)

    async def _tell(self, text: str, speak: bool) -> None:
        takes = inspect.signature(self.ctx.publish).parameters
        paced = {"paced": True} if "paced" in takes or any(p.kind is p.VAR_KEYWORD for p in takes.values()) else {}
        ask = f" {self.react_hint}" if speak else " Just keep it in mind; no need to answer."
        try:
            await self.ctx.publish(text + ask, kind=self.name, ttl_s=60, requires_reply=speak, **paced)
        except RuntimeError:
            pass
