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

from pipecat.services.llm_service import FunctionCallParams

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
# As in chess and checkers: «что ты припасла» to a person nobody had told her about (CD19).
# No example of what not to say: «ты сдалась», «что ты задумала» came back 5 times
# in 10 lines while the ask forbade them by name (live check 2026-12-29).
NO_GENDER = (
    " Speak to the person as «you», never about them. Unless you know whether they are a man or a woman, let no word"
    " show it: in Russian and Ukrainian use only the present or the future tense about them («ходишь», «берёшь»,"
    " «сдаёшься»)."
)

_ctx: PluginContext | None = None


SUIT_NAMES = {"s": "spades", "h": "hearts", "d": "diamonds", "c": "clubs"}
RANK_NAMES = {
    "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven",
    "8": "eight", "9": "nine", "T": "ten", "J": "jack", "Q": "queen", "K": "king", "A": "ace",
}


def card_words(card: str) -> str:
    """ "Th" -> "the ten of hearts": codes read aloud came out as «Тип» (aisuka D220)."""
    text = str(card or "")
    if len(text) != 2 or text[0] not in RANK_NAMES or text[1] not in SUIT_NAMES:
        return text
    return f"the {RANK_NAMES[text[0]]} of {SUIT_NAMES[text[1]]}"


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
        # "put X on the table" read as the other side's attack: she said
        # «ну ты и давишь» about her own card (CD15).
        "attack": f"attacked with {card_words(move.get('card', ''))}",
        # Which card it beat, and that the table is empty now: one piece of news
        # tells the beat and her next attack together (CD19).
        "defend": f"beat {card_words(move['beat']) if move.get('beat') else 'a card'} with {card_words(move.get('card', ''))}"
        + (", and that ended the bout" if move.get("ended") else ""),
        "take": "took the cards",
        "pass": "said «бито» (passed)",
    }.get(action, action)


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


class SeesTheTable:
    """Every line she hears about this table carries where it stands (roadmap 6.5 item 6).

    Mixed into a card game: its `situation(seat)` says the table in plain
    words as that seat may see it, and never a card in anyone's hand.
    """

    name: str

    def who(self, seat: str, x: str) -> str:
        # The seat's own self in the first person ("I"), never "you": in her readout
        # (seat is her) the model, speaking to the person, read "you" as the person's and
        # so swapped the counts (aisuka D180, CD20). Everyone else keeps their name.
        if x == seat:
            return "I"
        names = {s.id: s.name for s in self.table.seats}  # type: ignore[attr-defined]
        return names.get(x, x)

    def tell(self, text: str, speak: bool) -> None:
        # Only lines about this table: not her moves at a friend's, nor news of a friend's game.
        home = text.startswith((f"At the {self.name} table", f"A game of {self.name} starts"))
        if home and self.on and HER in self.table.ids():  # type: ignore[attr-defined]
            text = f"{text} Now: {self.situation(HER)}"  # type: ignore[attr-defined]
        super().tell(text, speak)  # type: ignore[misc]


class Poker(SeesTheTable, TableGame):
    """Texas hold'em at one table; a new hand is dealt with the page's "deal"."""

    name = "poker"
    max_seats = 8
    react_hint = REACT + NO_GENDER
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

    def outcome(self):
        """The one who won every chip wins, the rest lose (SDK 1.25)."""
        e = self.engine
        if e is None or not e.winner:
            return None
        return {s.id: "win" if s.id == e.winner else "loss" for s in self.table.seats}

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

    def situation(self, seat: str = HER) -> str:
        """The table in plain words for `seat`: chips, the pot, the board, whose move; no hole cards."""
        e = self.engine
        if e is None or not self.on:
            return "No game of poker is going on."
        order = sorted((p for p in e.players), key=lambda p: p.seat != seat)

        def state(p) -> str:
            if p.stack == 0 and not p.in_hand:
                return f"{self.who(seat, p.seat)} 0 (out of chips)"
            note = ", folded" if p.folded and p.cards else ", all in" if p.all_in else ""
            return f"{self.who(seat, p.seat)} {p.stack}{note}"

        parts = ["Chips (not counting the pot): " + "; ".join(state(p) for p in order) + "."]
        if e.in_progress:
            board = ", ".join(card_words(c) for c in e.board) if e.board else "no cards yet"
            parts.append(f"Hand {e.hand_no}, {e.street}: on the board {board}; the pot is {plural(e.pot(), 'chip')}.")
            if e.current_bet:
                parts.append(f"The bet this street is {e.current_bet}.")
        elif e.last_result:
            won = e.last_result.get("won", {})
            went = ", ".join(f"{self.who(seat, x)} ({plural(n, 'chip')})" for x, n in won.items())
            parts.append(f"Hand {e.hand_no} is over: the pot went to {went}.")
        top = max(p.stack for p in e.players)
        leaders = [p.seat for p in order if p.stack == top]
        if e.winner:
            parts.append(f"The game is over: {self.who(seat, e.winner)} won every chip.")
        else:
            if len(leaders) == len(e.players):
                parts.append("Everyone has as many chips.")
            else:
                parts.append(f"Most chips: {' and '.join(self.who(seat, x) for x in leaders)}.")
            actor = e.to_act()
            parts.append(f"Next to act: {self.who(seat, actor)}." if actor else "Waiting for the next hand to be dealt.")
        return " ".join(parts)

    def news(self):
        engine = self.engine
        if engine is None or engine.street != "showdown" or engine.hand_no == self.last_hand:
            return [], False
        self.last_hand = engine.hand_no
        won = engine.last_result.get("won", {})
        names = {s.id: s.name for s in self.table.seats}
        winners = ", ".join(f"{'I' if s == HER else names.get(s, s)} ({n} chips)" for s, n in won.items())
        lines = [f"The hand is over; the pot went to {winners}."]
        big = HER in won or any(n >= 200 for n in won.values())
        if engine.winner:
            lines.append(f"The game is over: {'I' if engine.winner == HER else names.get(engine.winner)} won every chip.")
            big = True
        return lines, big


class DurakGame(SeesTheTable, TableGame):
    """Podkidnoy durak for two to six."""

    name = "durak"
    max_seats = 6
    react_hint = REACT + NO_GENDER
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
        card = str(move.get("card") or "")
        bout = (self.engine.last_bout or {}).get("n", 0)
        self.engine.act(seat, str(move.get("action", "")), card, int(move.get("target", -1)))
        if move.get("action") == "defend":
            last = self.engine.last_bout or {}
            move["ended"] = last.get("n", 0) != bout
            pairs = last["table"] if move["ended"] else self.engine.view(set())["table"]
            move["beat"] = next(p["attack"] for p in pairs if p["defend"] == card)

    def position(self, view, seat):
        """The table as it is: the bout already swept off is for the page to show, not for her to play."""
        return super().position({k: v for k, v in view.items() if k != "last_bout"}, seat)

    def view(self, mine):
        return self.engine.view(mine) if self.engine else {}

    def finished(self):
        return self.engine is None or self.engine.over

    def outcome(self):
        """The durak loses, everyone out of cards wins; nobody left with cards is a draw (SDK 1.25)."""
        e = self.engine
        if e is None or not e.over:
            return None
        return {
            s.id: ("draw" if not e.durak else "loss" if s.id == e.durak else "win")
            for s in self.table.seats
        }

    def bot_move(self, view, seat, legal):
        return durak_move(view, seat, legal, self.rng)

    def describe(self, move):
        return describe_move("durak", move)

    def situation(self, seat: str = HER) -> str:
        """The table in plain words for `seat`: cards in each hand (how many), trumps, the deck, the bout; no card in a hand."""
        e = self.engine
        if e is None or not self.on:
            return "No game of durak is going on."
        order = sorted(e.players, key=lambda p: p.seat != seat)
        playing = [p for p in order if not p.out]
        parts = ["Cards in hand: " + ", ".join(f"{self.who(seat, p.seat)} {len(p.hand)}" for p in playing) + "."]
        if e.order:
            parts.append("Out of the game (no cards left): " + ", ".join(self.who(seat, x) for x in e.order) + ".")
        trump = SUIT_NAMES.get(e.trump, e.trump)
        if e.deck:
            parts.append(
                f"Trumps are {trump} ({card_words(e.trump_card)} lies under the deck). "
                f"The deck has {plural(len(e.deck), 'card')} left; {len(e.discard)} in the discard."
            )
        else:
            parts.append(f"Trumps are {trump}. The deck is empty; {len(e.discard)} in the discard.")
        if e.over:
            durak = self.who(seat, e.durak) if e.durak else "nobody"
            parts.append(f"The game is over: {durak} {'am' if durak == 'I' else 'is'} the durak.")
            return " ".join(parts)
        bout = []
        for pair in e.table:
            attack = card_words(pair.attack)
            bout.append(f"{attack} beaten by {card_words(pair.defend)}" if pair.defend else f"{attack} not beaten yet")
        attacker, defender = self.who(seat, e.attacker), self.who(seat, e.defender)
        parts.append(f"{attacker[:1].upper() + attacker[1:]} attack{'' if attacker == 'I' else 's'}, {defender} defend{'' if defender == 'I' else 's'}.")
        if bout:
            parts.append("On the table: " + ", ".join(bout) + ".")
        if e.taking:
            parts.append(f"{defender[:1].upper() + defender[1:]} {'am' if defender == 'I' else 'is'} taking the cards.")
        if not e.deck:
            fewest = min(len(p.hand) for p in playing)
            closest = [p.seat for p in playing if len(p.hand) == fewest]
            if len(closest) < len(playing):
                parts.append(f"Closest to getting out: {' and '.join(self.who(seat, x) for x in closest)}.")
        parts.append(self.next_step(seat))
        return " ".join(p for p in parts if p)

    def next_step(self, seat: str) -> str:
        """Who does what next, in full: she asked the person to beat when nothing was left to beat (CD19)."""
        e = self.engine
        waiting = e.waiting_for() if e else []
        if not waiting:
            return ""
        who = " or ".join(self.who(seat, x) for x in waiting)
        who = who[:1].upper() + who[1:]
        if not e.table:
            # «Хороший заход» was said to an empty table, «твой ход» on her own turn (CD19).
            whose = "it is my own turn, not theirs" if waiting == [seat] else "they have not put a card down yet"
            return f"No card is on the table. Next to move: {who}, with a new attack; {whose}."
        if waiting == [e.defender]:
            cards = " and ".join(card_words(p.attack) for p in e.table if not p.defend)
            return f"Next to move: {who}, to beat {cards} or take the cards."
        nothing = "" if e.taking else "nothing is left to beat; "
        return f"Next to move: {who}; {nothing}they may only add a card of a rank on the table or pass."

    def news(self):
        if self.engine is None or not self.engine.over or self.told_end:
            return [], False
        self.told_end = True
        names = {s.id: s.name for s in self.table.seats}
        loser = self.engine.durak
        if loser == HER:
            end = "I lost and am the durak (the fool)."
        elif not loser:
            end = "a draw, nobody is the durak."
        else:
            won = "I won, I got rid of my cards; " if HER in names else ""
            end = f"{won}{names.get(loser, 'nobody')} lost and is the durak (the fool)."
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


async def poker_situation(params: FunctionCallParams):
    """How the poker game at the owner's table stands: everyone's chips, the pot, the board, who leads, whose move.

    Call it whenever someone asks how the game is going, how many chips
    anyone has, or who is winning; answer only from what it returns. It
    never tells anyone's cards.
    """
    await params.result_callback({"situation": room("poker").situation(HER)})


async def durak_situation(params: FunctionCallParams):
    """How the durak game at the owner's table stands: cards in each hand, trumps, the deck, the bout, whose move.

    Call it whenever someone asks how the game is going, how many cards
    anyone has, or who is about to lose; answer only from what it returns.
    It never tells what cards anyone holds.
    """
    await params.result_callback({"situation": room("durak").situation(HER)})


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
    ctx.add_tool(poker_situation)
    ctx.add_tool(durak_situation)
    if not PAGE.exists():
        return
    page = PAGE.read_text("utf-8")
    for game in ("poker", "durak"):
        ctx.add_app(game, TITLES[game], page.replace("/*GAME*/", game), _app(game), places=PLACES, guests=True)
