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
import random
from pathlib import Path
from typing import Any

from aiko.sdk import PluginContext, Sensor, TableGame
from aiko.sdk.table import HER

from .bots import durak_move, holdem_move
from .durak import Durak
from .holdem import Holdem

PAGE = Path(__file__).with_name("table.html")

TITLES = {
    "poker": {"en": "Poker", "uk": "Покер", "ru": "Покер", "es": "Póquer", "ja": "ポーカー"},
    "durak": {"en": "Durak", "uk": "Дурень", "ru": "Дурак", "es": "Durak", "ja": "ドゥラク"},
}
REACT = "React the way you would at a real card table, in your own character, in one short line; never say what cards you hold."

_ctx: PluginContext | None = None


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


class Poker(TableGame):
    """Texas hold'em at one table; a new hand is dealt with the page's "deal"."""

    name = "poker"
    max_seats = 8
    react_hint = REACT
    # For her own moves (SDK 1.24): she chooses, the bot only stands in.
    rules_hint = (
        "Texas hold'em, no limit. You see your own two cards ('??' are hidden), the board, the pot, "
        "every stack and bet. 'raise to N' means your total bet this street becomes N."
    )

    def options(self, seat, legal):
        out = [{"action": a} for a in ("fold", "check") if legal.get(a)]
        if legal.get("call"):
            out.append({"action": "call", "amount": int(legal["call"])})
        if legal.get("raise"):
            least, most = (int(x) for x in legal["raise"])
            pot = self.engine.pot() if self.engine else least
            for amount in sorted({least, min(max(least, pot), most), most}):
                out.append({"action": "raise", "amount": amount})
        return out

    def label(self, move):
        if move["action"] == "raise":
            return f"raise to {move['amount']}"
        if move["action"] == "call":
            return f"call {move['amount']}"
        return move["action"]

    def __init__(self, rng: random.Random | None = None, ctx: Any = None) -> None:
        super().__init__(rng, ctx)
        self.engine: Holdem | None = None
        self.last_hand = 0

    def new_game(self, seats):
        self.engine = Holdem([s.id for s in seats], self.rng)
        self.engine.deal()

    def waiting(self):
        seat = self.engine.to_act() if self.engine else ""
        return [seat] if seat else []

    def legal(self, seat):
        return self.engine.legal(seat) if self.engine else {}

    def play(self, seat, move):
        assert self.engine is not None
        self.engine.act(seat, str(move.get("action", "")), int(move.get("amount") or 0))

    def view(self, mine):
        return self.engine.view(mine) if self.engine else {}

    def finished(self):
        return self.engine is None or bool(self.engine.winner)

    def bot_move(self, view, seat, legal):
        return holdem_move(view, seat, legal, self.rng)

    def describe(self, move):
        return describe_move("poker", move)

    def extra(self, op, request):
        if op != "deal":
            return None
        if self.engine is not None and not self.engine.in_progress and not self.engine.winner:
            self.engine.deal()
            self.changed()
        return self.state(request)

    def news(self):
        engine = self.engine
        if engine is None or engine.street != "showdown" or engine.hand_no == self.last_hand:
            return [], False
        self.last_hand = engine.hand_no
        won = engine.last_result.get("won", {})
        names = {s.id: s.name for s in self.table.seats}
        winners = ", ".join(f"{'you' if s == HER else names.get(s, s)} ({n} chips)" for s, n in won.items())
        lines = [f"The hand is over; the pot went to {winners}."]
        big = HER in won or any(n >= 200 for n in won.values())
        if engine.winner:
            lines.append(f"The game is over: {'you' if engine.winner == HER else names.get(engine.winner)} won every chip.")
            big = True
        return lines, big


class DurakGame(TableGame):
    """Podkidnoy durak for two to six."""

    name = "durak"
    max_seats = 6
    react_hint = REACT
    # For her own moves (SDK 1.24): she chooses, the bot only stands in.
    rules_hint = (
        "Podkidnoy durak. Cards are rank+suit (e.g. 'QH', 'TS' = ten); 'trump' is the trump suit. "
        "'table' holds pairs of attack and defence. Attack with any card at first, then only ranks "
        "already on the table; defend an attack card (by its index) with a higher card of its suit or "
        "a trump; take when you cannot. The last one with cards is the durak."
    )

    def options(self, seat, legal):
        out = [{"action": "attack", "card": c} for c in legal.get("attack", [])]
        for target, cards in (legal.get("defend") or {}).items():
            out += [{"action": "defend", "card": c, "target": int(target)} for c in cards]
        out += [{"action": a} for a in ("take", "pass") if legal.get(a)]
        return out

    def label(self, move):
        if move["action"] == "defend":
            return f"beat attack #{move['target']} with {move['card']}"
        if move["action"] == "attack":
            return f"attack with {move['card']}"
        return move["action"]

    def __init__(self, rng: random.Random | None = None, ctx: Any = None) -> None:
        super().__init__(rng, ctx)
        self.engine: Durak | None = None
        self.told_end = False

    def new_game(self, seats):
        self.engine = Durak([s.id for s in seats], self.rng)
        self.told_end = False

    def waiting(self):
        return self.engine.waiting_for() if self.engine else []

    def legal(self, seat):
        return self.engine.legal(seat) if self.engine else {}

    def play(self, seat, move):
        assert self.engine is not None
        self.engine.act(seat, str(move.get("action", "")), str(move.get("card") or ""), int(move.get("target", -1)))

    def view(self, mine):
        return self.engine.view(mine) if self.engine else {}

    def finished(self):
        return self.engine is None or self.engine.over

    def bot_move(self, view, seat, legal):
        return durak_move(view, seat, legal, self.rng)

    def describe(self, move):
        return describe_move("durak", move)

    def news(self):
        if self.engine is None or not self.engine.over or self.told_end:
            return [], False
        self.told_end = True
        names = {s.id: s.name for s in self.table.seats}
        loser = self.engine.durak
        end = "you are the durak (the fool)." if loser == HER else f"{names.get(loser, 'nobody')} is the durak."
        return [f"The game is over: {end}"], True


GAMES: dict[str, type[TableGame]] = {"poker": Poker, "durak": DurakGame}


def Room(game: str, rng: random.Random | None = None) -> TableGame:  # noqa: N802 - a factory named like the class it was
    """A table of this game, telling the companion here through the plugin's context."""
    return GAMES[game](rng, _ctx)


ROOMS: dict[str, TableGame] = {}


def room(game: str) -> TableGame:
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
    "sit": {"en": "Sit down", "uk": "Сісти за стіл", "ru": "Сесть за стол", "es": "Sentarse", "ja": "席に着く"},
    "start": {"en": "Start", "uk": "Почати", "ru": "Начать", "es": "Empezar", "ja": "開始"},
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
