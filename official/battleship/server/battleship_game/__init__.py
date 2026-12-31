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

from pipecat.services.llm_service import FunctionCallParams

from aiko.sdk import PluginContext, Sensor, TableGame, two_sides
from aiko.sdk.table import HER

from .bot import cell_name, fire_move
from .fleet import Battle

PAGE = Path(__file__).with_name("sea.html")
TITLE = {
    "en": "Battleship",
    "uk": "Морський бій",
    "ru": "Морской бой",
    "es": "Batalla naval",
    "ja": "バトルシップ",
}
PLACES = {
    "sit": {
        "en": "Sit down",
        "uk": "Сісти",
        "ru": "Сесть",
        "es": "Sentarse",
        "ja": "席に着く",
    },
    "start": {
        "en": "Start",
        "uk": "Почати",
        "ru": "Начать",
        "es": "Empezar",
        "ja": "開始",
    },
    "shuffle": {
        "en": "Shuffle the ships",
        "uk": "Перемішати кораблі",
        "ru": "Перемешать корабли",
        "es": "Recolocar los barcos",
        "ja": "船を並べ直す",
    },
}

_ctx: PluginContext | None = None


# What a shot did, in what she hears: she guessed it before (aisuka D219).
SHOT_WORDS = {"miss": "a miss", "hit": "a hit", "sunk": "sunk a ship"}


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
        result = self.battle.act(seat, move, self.rng)
        if move.get("action") == "fire":
            # Kept with the move, so what she hears says whether it hit (aisuka D219).
            move["result"] = result

    def view(self, mine):
        return self.battle.view(mine) if self.battle else {}

    def finished(self):
        return self.battle is None or self.battle.over

    def outcome(self):
        """Who won, per seat, for the players' ratings (SDK 1.25)."""
        g = self.battle
        if g is None or not g.over:
            return None
        out = {}
        for s in self.table.seats:
            side = g.side_of(s.id)
            if side < 0:
                continue
            out[s.id] = "draw" if g.winner == -2 else "win" if g.winner == side else "loss"
        return out

    def bot_move(self, view, seat, legal):
        return fire_move(view, seat, legal, self.rng)

    def describe(self, move):
        if move.get("action") == "fire":
            shot = f"fired at {cell_name(move['cell'])}"
            said = SHOT_WORDS.get(str(move.get("result") or ""))
            return f"{shot}: {said}" if said else shot
        return (
            "set your ships"
            if move.get("action") == "ready"
            else str(move.get("action", ""))
        )

    def situation(self, seat: str = HER) -> str:
        """The battle in plain words for `seat`'s side: what she answers "how am I doing?" from."""
        b = self.battle
        if b is None:
            return "No game of Battleship is going on."
        side = b.side_of(seat)
        playing = side >= 0
        # Third person throughout, and first person ("My fleet", "I am ahead", "me") for
        # her own side — never "your"/"this side", which the model, speaking to the person,
        # read as the person's and so swapped the counts (D180).
        names = {s.id: (s.name or "the owner") for s in self.table.seats}
        if not playing:
            sides = [
                " and ".join(names.get(x, x) for x in members) for members in b.sides
            ]
            side, own, other = 0, f"{sides[0]}'s fleet", f"{sides[1]}'s fleet"
        else:
            other_names = " and ".join(names.get(x, x) for x in b.sides[1 - side])
            own, other = "My fleet", f"{other_names}'s fleet"

        def line(label: str, st: dict) -> str:
            text = (
                f"{label}: {st['afloat']} of {st['ships']} ships afloat, "
                f"{st['decks_left']} of {st['decks']} decks not hit"
            )
            if st["wounded"]:
                text += f", {st['wounded']} hit but not sunk"
            return text + "."

        parts = [line(own, b.standing(side)), line(other, b.standing(1 - side))]
        if not b.started:
            parts.append("The ships are still being set.")
        elif b.over:
            parts.append(
                "The game is over: "
                + ("this side won." if b.winner == side else "this side lost.")
            )
        else:
            lead = b.lead(side)
            word = (
                "far ahead"
                if lead >= 0.4
                else "ahead"
                if lead >= 0.1
                else "far behind"
                if lead <= -0.4
                else "behind"
                if lead <= -0.1
                else "about even"
            )
            parts.append(f"I am {word}." if playing else f"This side is {word}.")
            shooter = b.waiting()
            if shooter:
                who = "me" if playing and shooter[0] == seat else names.get(shooter[0], shooter[0])
                parts.append(f"Next to fire: {who}.")
        return " ".join(parts)

    def tell(self, text: str, speak: bool) -> None:
        # Every line she hears about the battle carries where it stands, so she never guesses counts.
        if self.battle is not None and HER in self.table.ids():
            text = f"{text} Now: {self.situation(HER)}"
        super().tell(text, speak)

    def news(self):
        b = self.battle
        if b is None or not b.last:
            return [], False
        key = (b.last.get("seat"), tuple(b.last.get("cell", [])), b.over)
        if key == self.told:
            return [], False
        self.told = key
        her_side = b.side_of(HER)
        names = {s.id: ("I" if s.id == HER else s.name) for s in self.table.seats}
        last = b.last
        lines: list[str] = []
        big = False
        if last["result"] == "sunk":
            if last["side"] == her_side:
                lines.append(
                    f"{names.get(last['seat'], 'my side').capitalize()} sank a ship of the other side."
                )
            elif her_side >= 0:
                lines.append(
                    f"{names.get(last['seat'], 'they')} sank one of my ships."
                )
            big = True
        if b.over:
            won = b.winner == her_side
            lines.append(
                "The game is over: I won."
                if won
                else "The game is over: I lost."
            )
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


async def battleship_situation(params: FunctionCallParams):
    """How the Battleship game stands: ships and decks left on each side, who is ahead, whose shot.

    Call it whenever someone asks how the game is going, how many ships are
    left, or who is winning; answer only from what it returns.
    """
    await params.result_callback({"situation": game().situation(HER)})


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
    ctx.add_tool(battleship_situation)
    if PAGE.exists():
        ctx.add_app(
            "battleship",
            TITLE,
            PAGE.read_text("utf-8"),
            _call,
            places=PLACES,
            guests=True,
        )
