"""Battleship with friends and companions: two fleets, two sides.

One app, "Battleship", offered to friends (`guests=True`). Who sits decides
the sides: the owner against her when they sit alone, otherwise each person
with the companion they brought is one side (the owner and her against a
friend and theirs, or one person against another). Teammates take the
side's shots in turn. The table and the companions' moves are
`aiko.sdk.TableGame` (SDK 1.21, sides by `two_sides`, 1.22); this file holds only the rules.
"""

from __future__ import annotations

import asyncio
import random
from pathlib import Path
from typing import Any

from aiko.sdk import PluginContext, Sensor, TableGame, two_sides
from aiko.sdk.table import HER

from .bot import cell_name, fire_move
from .fleet import Battle

PAGE = Path(__file__).with_name("sea.html")
TITLE = {"en": "Battleship", "uk": "Морський бій", "ru": "Морской бой", "es": "Batalla naval", "ja": "バトルシップ"}
PLACES = {
    "sit": {"en": "Sit down", "uk": "Сісти", "ru": "Сесть", "es": "Sentarse", "ja": "席に着く"},
    "start": {"en": "Start", "uk": "Почати", "ru": "Начать", "es": "Empezar", "ja": "開始"},
    "shuffle": {"en": "Shuffle the ships", "uk": "Перемішати кораблі", "ru": "Перемешать корабли", "es": "Recolocar los barcos", "ja": "船を並べ直す"},
}

_ctx: PluginContext | None = None


class Battleship(TableGame):
    name = "Battleship"
    min_seats = 2
    max_seats = 4
    react_hint = "React the way you would in a game of Battleship, in your own character, in one short line; never say where your ships are."
    # For her own moves (SDK 1.24): she chooses, the bot only stands in.
    rules_hint = (
        "Battleship on 10x10, cells [row, col] from 0. 'seas' has both sides' seas (your side is "
        "the one listing your seat in 'sides'): on the other sea you see only your hits, misses, "
        "cleared cells (no ship can be there) and sunk ships. After a hit, fire next to it along a "
        "line until the ship sinks; ships never touch. Sink every ship first to win."
    )

    def options(self, seat, legal):
        # Setting up: her fleet is laid out at random already; she just says ready.
        if "ready" in legal:
            return [{"action": "ready"}]
        return super().options(seat, legal)

    def __init__(self, rng: random.Random | None = None, ctx: Any = None) -> None:
        super().__init__(rng, ctx)
        self.battle: Battle | None = None
        self.told: tuple = ()

    def can_start(self, seats):
        if len(two_sides(seats)) != 2:
            return "Battleship is two sides: two people, or you and your companion"
        return super().can_start(seats)

    def new_game(self, seats):
        self.battle = Battle(two_sides(seats), self.rng)
        self.told = ()

    def waiting(self):
        return self.battle.waiting() if self.battle else []

    def legal(self, seat):
        return self.battle.legal(seat) if self.battle else {}

    def play(self, seat, move):
        assert self.battle is not None
        self.battle.act(seat, move, self.rng)

    def view(self, mine):
        return self.battle.view(mine) if self.battle else {}

    def finished(self):
        return self.battle is None or self.battle.over

    def bot_move(self, view, seat, legal):
        return fire_move(view, seat, legal, self.rng)

    def describe(self, move):
        if move.get("action") == "fire":
            return f"fired at {cell_name(move['cell'])}"
        return "set your ships" if move.get("action") == "ready" else str(move.get("action", ""))

    def news(self):
        b = self.battle
        if b is None or not b.last:
            return [], False
        key = (b.last.get("seat"), tuple(b.last.get("cell", [])), b.over)
        if key == self.told:
            return [], False
        self.told = key
        her_side = b.side_of(HER)
        names = {s.id: ("you" if s.id == HER else s.name) for s in self.table.seats}
        last = b.last
        lines: list[str] = []
        big = False
        if last["result"] == "sunk":
            if last["side"] == her_side:
                lines.append(f"{names.get(last['seat'], 'your side').capitalize()} sank a ship of the other side.")
            elif her_side >= 0:
                lines.append(f"{names.get(last['seat'], 'they')} sank one of your ships.")
            big = True
        if b.over:
            won = b.winner == her_side
            lines.append("The game is over: your side won." if won else "The game is over: your side lost.")
            big = True
        return lines, big


GAME: Battleship | None = None


def game() -> Battleship:
    global GAME
    if GAME is None:
        GAME = Battleship(ctx=_ctx)
    return GAME


async def _call(request: dict[str, Any]) -> dict:
    return await game().call(request)


class SeaWatch(Sensor):
    """Keeps the plugin able to tell her about the battle while a conversation runs."""

    name = "battleship"

    async def run(self, ctx: PluginContext) -> None:
        await asyncio.Event().wait()


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    ctx.add_sensor(SeaWatch())
    if PAGE.exists():
        ctx.add_app("battleship", TITLE, PAGE.read_text("utf-8"), _call, places=PLACES, guests=True)
