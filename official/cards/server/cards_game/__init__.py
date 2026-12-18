"""Card games at one table with friends and companions: hold'em poker and durak.

Two apps, "Poker" and "Durak", each one table (`aiko.sdk.Table`, SDK 1.20)
offered to friends (`guests=True`, SDK 1.19). The owner sits with or
without her; a friend joins from their own Aiko app over the home network
or Hamachi, alone or with their own companion. Everyone sees only their own
cards: the plugin answers each call with the hands of the seats that caller
plays (`Table.mine`).

Her moves are made here by `bots.py` from what her seat may see. A friend's
companion is played on the friend's own Core: their app asks this same
plugin there (`aiko.home({"op": "decide", ...})`), which picks the move
from the seat's view, tells that companion what she did, and hands the move
back to the page, which plays it at the host's table.

Chips are play chips: nothing here is worth money.
"""

from __future__ import annotations

import asyncio
import inspect
import random
from pathlib import Path
from typing import Any

from aiko.sdk import PluginContext, Sensor, Table
from aiko.sdk.table import HER, caller_id, companion_of

from .bots import durak_move, holdem_move
from .durak import Durak
from .holdem import Holdem

PAGE = Path(__file__).with_name("table.html")

TITLES = {
    "poker": {"en": "Poker", "uk": "Покер", "ru": "Покер"},
    "durak": {"en": "Durak", "uk": "Дурень", "ru": "Дурак"},
}
MAX_SEATS = {"poker": 8, "durak": 6}
# How often she comments on an ordinary move of her own; big moments always.
CHAT_CHANCE = 0.35

_ctx: PluginContext | None = None
_rng = random.Random()
_telling: set = set()


async def _tell(text: str, speak: bool) -> None:
    """Let the companion on this Core know; quiet when no conversation runs."""
    if _ctx is None:
        return
    takes = inspect.signature(_ctx.publish).parameters
    paced = {"paced": True} if "paced" in takes or any(p.kind is p.VAR_KEYWORD for p in takes.values()) else {}
    ask = (
        " React the way you would at a real card table, in your own character, in one short line; never say what cards you hold."
        if speak
        else " Just keep it in mind; no need to answer."
    )
    try:
        await _ctx.publish(text + ask, kind="cards", ttl_s=60, requires_reply=speak, **paced)
    except RuntimeError:
        pass


def _tell_later(text: str, speak: bool) -> None:
    try:
        task = asyncio.get_running_loop().create_task(_tell(text, speak))
    except RuntimeError:
        return
    _telling.add(task)
    task.add_done_callback(_telling.discard)


def describe_move(game: str, move: dict) -> str:
    action = move.get("action", "")
    if game == "poker":
        return {
            "fold": "folded",
            "check": "checked",
            "call": "called",
            "raise": f"raised to {move.get('amount', 0)} chips",
        }.get(action, action)
    return {
        "attack": f"put {move.get('card', '')} on the table",
        "defend": f"beat a card with {move.get('card', '')}",
        "take": "took the cards",
        "pass": "said «бито» (passed)",
    }.get(action, action)


class Room:
    """One table: its seats and the game being played at it."""

    def __init__(self, game: str, rng: random.Random | None = None) -> None:
        self.game = game
        self.rng = rng or _rng
        self.table = Table(max_seats=MAX_SEATS[game])
        self.engine: Holdem | Durak | None = None
        self.version = 0
        self.last_hand = 0

    # -- the engine --

    def _waiting(self) -> list[str]:
        if self.engine is None:
            return []
        if isinstance(self.engine, Holdem):
            seat = self.engine.to_act()
            return [seat] if seat else []
        return self.engine.waiting_for()

    def _legal(self, seat: str) -> dict:
        if self.engine is None:
            return {}
        return self.engine.legal(seat)

    def _apply(self, seat: str, move: dict) -> None:
        assert self.engine is not None
        if isinstance(self.engine, Holdem):
            self.engine.act(seat, str(move.get("action", "")), int(move.get("amount") or 0))
        else:
            self.engine.act(seat, str(move.get("action", "")), str(move.get("card") or ""), int(move.get("target", -1)))
        self.version += 1

    def _her_moves(self) -> list[dict]:
        """Play her seat for as long as the game waits on her."""
        done: list[dict] = []
        for _ in range(40):
            if self.engine is None or HER not in self._waiting():
                break
            legal = self._legal(HER)
            if not legal:
                break
            view = self.engine.view({HER})
            move = holdem_move(view, HER, legal, self.rng) if self.game == "poker" else durak_move(view, HER, legal, self.rng)
            if not move:
                break
            try:
                self._apply(HER, move)
            except ValueError:
                break
            done.append(move)
        return done

    # -- what a caller sees --

    def state(self, request: dict) -> dict:
        mine = self.table.mine(request)
        view = self.engine.view(mine) if self.engine is not None else {}
        waiting = self._waiting()
        return {
            "game": self.game,
            "version": self.version,
            "me": caller_id(request),
            "mine": sorted(mine),
            "seats": self.table.view(),
            "playing": self.engine is not None and not self._finished(),
            "view": view,
            "waiting": waiting,
            "legal": {s: self._legal(s) for s in mine if self._legal(s)},
        }

    def _finished(self) -> bool:
        if self.engine is None:
            return True
        if isinstance(self.engine, Holdem):
            return bool(self.engine.winner)
        return self.engine.over

    # -- requests --

    async def call(self, request: dict) -> dict:
        op = request.get("op")
        if op == "hello":
            # Asked at home by a friend's page: who the companion on this Core is.
            return {"companion": companion_of(request)}
        if op == "decide":
            return await self._decide(request)
        if op == "news":
            self._news_at_home(request)
            return {"ok": True}
        if op == "sit":
            if self.engine is not None and not self._finished():
                return {**self.state(request), "error": "a game is on; wait for it to end"}
            wanted = request.get("companion")
            if caller_id(request) == "owner":
                companion = companion_of(request) if wanted else None
                if wanted and not companion:
                    companion = {"name": "Aiko"}
            else:
                companion = wanted if isinstance(wanted, dict) else None
            self.table.sit(request, name=str(request.get("name") or ""), companion=companion)
            self.version += 1
        elif op == "leave":
            if self.engine is not None and not self._finished():
                return {**self.state(request), "error": "a game is on; wait for it to end"}
            self.table.leave(request)
            self.version += 1
        elif op == "start":
            return await self._start(request)
        elif op == "deal":
            if isinstance(self.engine, Holdem) and not self.engine.in_progress and not self.engine.winner:
                self.engine.deal()
                self.version += 1
                await self._after(self.engine)
        elif op == "act":
            seat = str(request.get("seat") or "")
            if not self.table.controls(request, seat):
                return {**self.state(request), "error": "not your seat"}
            if self.engine is None:
                return {**self.state(request), "error": "no game"}
            try:
                self._apply(seat, request)
            except ValueError as e:
                return {**self.state(request), "error": str(e)}
            await self._after(self.engine)
        return self.state(request)

    async def _start(self, request: dict) -> dict:
        if caller_id(request) not in self.table.ids():
            return {**self.state(request), "error": "sit down first"}
        if self.engine is not None and not self._finished():
            return {**self.state(request), "error": "a game is on"}
        seats = self.table.ids()
        if self.game == "durak" and not 2 <= len(seats) <= 6:
            return {**self.state(request), "error": "durak is for two to six players"}
        if len(seats) < 2:
            return {**self.state(request), "error": "two players at least"}
        self.engine = Holdem(seats, self.rng) if self.game == "poker" else Durak(seats, self.rng)
        if isinstance(self.engine, Holdem):
            self.engine.deal()
        self.version += 1
        if HER in seats:
            names = ", ".join(s.name for s in self.table.seats if s.id != HER)
            _tell_later(f"A game of {self.game} starts at the owner's table with you and {names}.", True)
        await self._after(self.engine)
        return self.state(request)

    async def _after(self, engine: Holdem | Durak) -> None:
        """Her moves, then news for her about what happened."""
        moves = await asyncio.to_thread(self._her_moves)
        her = self.table.seat(HER)
        if her is None:
            return
        big = False
        lines = [f"You {describe_move(self.game, m)}." for m in moves]
        if isinstance(engine, Holdem) and engine.street == "showdown" and engine.hand_no != self.last_hand:
            self.last_hand = engine.hand_no
            won = engine.last_result.get("won", {})
            names = {s.id: s.name for s in self.table.seats}
            winners = ", ".join(f"{'you' if s == HER else names.get(s, s)} ({n} chips)" for s, n in won.items())
            lines.append(f"The hand is over; the pot went to {winners}.")
            big = HER in won or any(n >= 200 for n in won.values())
            if engine.winner:
                lines.append(f"The game is over: {'you' if engine.winner == HER else names.get(engine.winner)} won every chip.")
                big = True
        if isinstance(engine, Durak) and engine.over:
            names = {s.id: s.name for s in self.table.seats}
            loser = engine.durak
            lines.append(
                "The game is over: " + ("you are the durak (the fool)." if loser == HER else f"{names.get(loser, 'nobody')} is the durak.")
            )
            big = True
        if lines:
            _tell_later("At the card table: " + " ".join(lines), big or (bool(moves) and self.rng.random() < CHAT_CHANCE))

    async def _decide(self, request: dict) -> dict:
        """At home, for a friend's page: the move this Core's companion makes at a friend's table."""
        view = request.get("view") if isinstance(request.get("view"), dict) else {}
        legal = request.get("legal") if isinstance(request.get("legal"), dict) else {}
        seat = str(request.get("seat") or "")
        if not view or not legal or not seat:
            return {"error": "nothing to decide"}
        try:
            if self.game == "poker":
                move = await asyncio.to_thread(holdem_move, view, seat, legal, self.rng)
            else:
                move = durak_move(view, seat, legal, self.rng)
        except (KeyError, StopIteration, TypeError, ValueError):
            return {"error": "could not read the table"}
        if move:
            host = str(request.get("host") or "a friend")
            _tell_later(
                f"You are playing {self.game} at {host}'s table from the owner's app. You {describe_move(self.game, move)}.",
                self.rng.random() < CHAT_CHANCE,
            )
        return {"move": move}

    def _news_at_home(self, request: dict) -> None:
        """A friend's page tells the companion at home how a hand or a game ended."""
        host = str(request.get("host") or "a friend")[:40]
        event = request.get("event")
        if event == "hand":
            won = int(request.get("won") or 0)
            text = f"At {host}'s {self.game} table the hand is over; you " + (f"won {won} chips." if won else "won nothing.")
            _tell_later(text, won > 0)
        elif event == "game":
            text = f"The {self.game} game at {host}'s table is over: " + str(request.get("outcome") or "")[:120]
            _tell_later(text, True)


ROOMS: dict[str, Room] = {}


def room(game: str) -> Room:
    if game not in ROOMS:
        ROOMS[game] = Room(game)
    return ROOMS[game]


def _app(game: str):
    async def call(request: dict[str, Any]) -> dict:
        return await room(game).call(request)

    return call


class TableWatch(Sensor):
    """Keeps the plugin able to tell her about the table while a conversation runs."""

    name = "card table"

    async def run(self, ctx: PluginContext) -> None:
        await asyncio.Event().wait()


PLACES = {
    "sit": {"en": "Sit down", "uk": "Сісти за стіл", "ru": "Сесть за стол"},
    "start": {"en": "Start", "uk": "Почати", "ru": "Начать"},
}


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    ctx.add_sensor(TableWatch())
    if not PAGE.exists():
        return
    page = PAGE.read_text("utf-8")
    for game in ("poker", "durak"):
        ctx.add_app(game, TITLES[game], page.replace("/*GAME*/", game), _app(game), places=PLACES, guests=True)
