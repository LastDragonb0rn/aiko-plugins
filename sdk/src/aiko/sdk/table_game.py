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
- `end`: the owner ends a game nobody will finish (`can_end` in `state`), so
  that somebody else can sit down; nobody wins, and everybody stays seated;
- `act` (`seat` plus the move): a move for a seat the caller plays;
- `hello`, `decide`, `news`: asked by a friend's page on the friend's own
  Core (`aiko.home(...)`): who the companion here is, the move she makes at
  the friend's table (from that seat's view and legal moves), and how a
  hand or game she played there ended. She hears about it here, in her own
  voice, in the friend's app.

The owner's companion (seat `"her"`) is played here whenever the game waits
on her, and hears about her moves through `ctx.publish`. Her own model picks
each move (SDK 1.24, roadmap 6.5.5 "she plays herself"): `options` lists the
concrete moves a seat may make, `label` names each one, `position` says what
her seat sees, and `ctx.choose_move` (SDK 1.23, permission `brain =
["play"]`) answers with one of them and a short plan she keeps from move to
move. `bot_move` is only the fallback, when her brain is out or on an older
Core, and the table says so (`engine_moved` in `state`).
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
import pickle
import random
import re
import sys
import time
from pathlib import Path
from typing import Any

from .table import HER, OWNER, Seat, Table, caller_id, companion_of

# How often she comments on an ordinary move of her own; big moments always.
CHAT_CHANCE = 0.35
# A game nobody has touched for this long was left, not paused: opening it
# starts a new one instead of going on where nobody remembers (case M363).
LEFT_AFTER_S = 24 * 3600.0
# Her moves in a row at most, so a broken rule can never spin forever.
MAX_HER_MOVES = 60

#: The file in the plugin's data folder that keeps a table across a Core restart:
#: one per game, since one plugin may hold several (cards: poker and durak).
KEPT_TABLE = "table-{game}.pickle"
# What is never kept: Core's handles, locks, tasks, and what is asked anew.
_NOT_KEPT = frozenset(
    {"ctx", "rng", "_telling", "_her_turns", "score", "_score_asked", "_resume", "_next_ask"}
)


#: Told to her when a game starts: the people at the table hear her.
TALK_TO_THEM = (
    "Speak to the people at the table directly, as «you»; never about them "
    "in the third person, never as «the opponent»."
)


_SEAT_LABELS = re.compile(r"\b(Host|Guest)\b")


def seat_words(text: str) -> str:
    """Put plain words in place of the unnamed seat labels in what she reads (C121).

    A person with no name sits as "Host" or "Guest"; read aloud as a name she
    says «Host ведёт по фишкам». She reads "the owner" and "a guest" instead.
    """
    return _SEAT_LABELS.sub(lambda m: "the owner" if m.group(1) == "Host" else "a guest", text)


class TableGame:
    """A table, its seats and the game being played at it. Subclass and fill in the rules."""

    #: What the game is called in what she hears ("poker", "Battleship").
    name = "game"
    min_seats = 2
    max_seats = 6
    #: How she should react, appended to news she is asked to answer.
    react_hint = (
        "React the way you would at a real game table, in your own character, in one short line."
    )

    #: True only when every player sees everything (reversi, backgammon): her
    #: plan is then hers to say with the move. With hidden cards, tiles or
    #: ships her plan names them, so it is kept for her choices and never
    #: handed to her to speak (D220: «козырную Kc берегу на защиту»).
    open_information = False

    #: Asked of her after a move she chose herself: her line comes with the
    #: move and says the idea behind it (cases D166-D173).
    plan_ask = (
        "Say it now, with the move: in one short line, what you did and the idea "
        "of your plan, in your own character."
    )

    #: A few words on the game for her when she chooses a move: the rules in
    #: short and how to read the view ("cells are [row, column] from 0").
    rules_hint = ""
    #: How hard she tries, as she is told it.
    difficulty = ""

    def __init__(self, rng: random.Random | None = None, ctx: Any = None) -> None:
        self.rng = rng or random.Random()
        self.ctx = ctx
        self.table = Table(max_seats=self.max_seats)
        self.version = 0
        self.on = False
        self._telling: set = set()
        # Her plan per seat, kept from move to move; and whether the engine made her last move.
        self.plans: dict[str, str] = {}
        self.engine_moved = False
        self._her_turns = asyncio.Lock()
        # Whether the game that ended was kept for the players' ratings (SDK 1.25).
        self._recorded = False
        # The owner against her in this game (SDK 1.26): None until Core answers or on an older Core.
        self.score: dict | None = None
        self._score_asked = False
        # A table kept from before a Core restart (M333): taken back on the first
        # call, once the subclass has set up its own fields.
        self._resume = True
        # When the table last changed (wall time: it is kept across a restart).
        self.touched = time.time()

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

    def outcome(self) -> dict[str, str] | None:
        """How the finished game ended for each seat: `win`, `loss` or `draw` (SDK 1.25).

        Asked once, when `finished()` turns true; the table then keeps it
        for the players' ratings through `ctx.record_game` (needs
        `memory = ["games"]`). None (the default) keeps nothing.
        """
        return None

    def bot_move(self, view: dict, seat: str, legal: dict) -> dict | None:
        """A companion's move from what her seat sees. Runs in a thread."""
        raise NotImplementedError

    def describe(self, move: dict) -> str:
        """A move in a few words for her: "folded", "fired at B5"."""
        return str(move.get("action", ""))

    def options(self, seat: str, legal: dict) -> list[dict]:
        """Every concrete move `seat` may make now, as `play` takes them.

        The default reads the common shapes of `legal`: `{"pass": True}` is a
        move with that action, a list of dicts merges each one in, a list of
        cells (`[row, col]`) gives `cell`, a list of strings gives `card`.
        A game whose `legal` holds anything else (a range of amounts, a map)
        fills this in: until then the default gives an empty list, which
        leaves every move of that game to `bot_move` rather than offer her
        only part of what she may do.
        """
        out: list[dict] = []
        for action, value in legal.items():
            if value is False or value is None:
                continue
            if value is True:
                out.append({"action": action})
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        out.append({"action": action, **item})
                    elif isinstance(item, list | tuple):
                        out.append({"action": action, "cell": list(item)})
                    elif isinstance(item, str):
                        out.append({"action": action, "card": item})
                    else:
                        return []
            else:
                return []
        return out

    def label(self, move: dict) -> str:
        """A move as she reads and names it in her answer, short and unique among the options."""
        rest = " ".join(
            f"{k}={json.dumps(v, separators=(',', ':'), ensure_ascii=False)}"
            for k, v in move.items()
            if k != "action"
        )
        return f"{move.get('action', '')} {rest}".strip()

    def position(self, view: dict, seat: str) -> str:
        """What she is shown when she chooses: what her seat sees, and the rules in short."""
        seen = json.dumps(view, separators=(",", ":"), ensure_ascii=False, default=str)
        hint = f"{self.rules_hint}\n" if self.rules_hint else ""
        return f"{hint}You play the seat {seat!r}. What you see at the table (JSON): {seen}"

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

    def _left(self) -> bool:
        """Whether an unfinished game was left so long ago that it is over for everybody."""
        return self.playing and time.time() - self.touched > LEFT_AFTER_S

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
            # A game left half-way held the table: a friend could not sit down (case M448).
            "can_end": self.playing and caller_id(request) == OWNER,
            "view": self.view(mine) if self.on else {},
            "waiting": waiting,
            "legal": {s: legal for s in mine if s in waiting and (legal := self.legal(s))},
            # The engine had to make her last move (her brain was out): the page says so.
            "engine_moved": self.engine_moved,
            # The owner against her in this game, for the lobby: {"owner", "her", "draws"}.
            "score": self.score,
        }

    def changed(self) -> None:
        """Tell pages to draw again: call after any change outside `call`."""
        self.version += 1
        self.touched = time.time()
        self._record_if_over()
        self._keep()

    # ---- the table across a Core restart (M333) ---------------------------------------

    def _kept_file(self) -> Path | None:
        folder = getattr(self.ctx, "data_dir", None) if self.ctx is not None else None
        if not isinstance(folder, (str, Path)):
            return None
        game = (
            "".join(c if c.isalnum() else "-" for c in str(self.name).lower()).strip("-") or "game"
        )
        return Path(folder) / KEPT_TABLE.format(game=game)

    def _code(self) -> str:
        """The game's code, as a hash: a table kept by other code (an update) is not restored."""
        module = sys.modules.get(type(self).__module__)
        where = getattr(module, "__file__", None)
        digest = hashlib.sha256(type(self).__qualname__.encode())
        if where:
            for path in sorted(Path(where).parent.glob("*.py")):
                try:
                    digest.update(path.read_bytes())
                except OSError:
                    pass
        return digest.hexdigest()

    def _keep(self) -> None:
        """Keep the table (seats, the game, her plans) in the plugin's data folder."""
        path = self._kept_file()
        # Not before the kept table was taken back: that would write over it.
        if path is None or self._resume:
            return
        try:
            kept = {
                k: v
                for k, v in vars(self).items()
                if k not in _NOT_KEPT and not (inspect.isfunction(v) or inspect.ismethod(v))
            }
            data = pickle.dumps({"code": self._code(), "table": kept})
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_suffix(".part")
            part.write_bytes(data)
            part.replace(path)
        except Exception:  # noqa: BLE001 - a table that cannot be kept still plays
            pass

    def _restore(self) -> bool:
        """Take the table kept before a Core restart, when this same code kept it."""
        path = self._kept_file()
        if path is None or not path.exists():
            return False
        try:
            saved = pickle.loads(path.read_bytes())
            if saved.get("code") != self._code():
                return False
            # A table kept before `touched` was: as old as its file.
            self.touched = path.stat().st_mtime
            vars(self).update(saved["table"])
        except Exception:  # noqa: BLE001 - a broken file starts a fresh table
            return False
        return self.on

    def players(self, outcomes: dict[str, str]) -> list[dict]:
        """The seats as `ctx.record_game` wants them, with each seat's outcome."""
        out = []
        for s in self.table.seats:
            if s.id not in outcomes:
                continue
            role = (
                "owner"
                if s.id == OWNER
                else "her"
                if s.id == HER
                else "companion"
                if s.companion
                else "friend"
            )
            out.append({"name": s.name, "role": role, "outcome": outcomes[s.id]})
        return out

    def _record_if_over(self) -> None:
        if not self.on or self._recorded or not self.finished():
            return
        self._recorded = True
        record = getattr(self.ctx, "record_game", None) if self.ctx is not None else None
        if record is None:
            return
        try:
            outcomes = self.outcome()
        except Exception:  # noqa: BLE001 - a rating is never worth breaking the game
            return
        players = self.players(outcomes or {})
        if len(players) < 2:
            return
        try:
            task = asyncio.get_running_loop().create_task(self._record(record, players))
        except RuntimeError:
            return
        self._telling.add(task)
        task.add_done_callback(self._telling.discard)

    async def _record(self, record: Any, players: list[dict]) -> None:
        try:
            await record(self.name, players)
        except Exception:  # noqa: BLE001 - no permission or an older Core: the game goes on
            return
        if await self.load_score():
            self.version += 1  # the lobby shows the new score

    async def load_score(self) -> bool:
        """Ask Core for the owner's score against her (SDK 1.26); True when it came."""
        self._score_asked = True
        ask = getattr(self.ctx, "game_score", None) if self.ctx is not None else None
        if ask is None:
            return False
        try:
            got = await ask(self.name)
        except Exception:  # noqa: BLE001 - no permission or an older Core: no score shown
            return False
        self.score = {k: int(got.get(k) or 0) for k in ("owner", "her", "draws")}
        return True

    def score_words(self) -> str:
        """The score for her at the start of a game, or "" with none yet."""
        s = self.score
        if not s or not any(s.values()):
            return ""
        words = f"Your score in {self.name} against the owner: you won {s['her']}, they won {s['owner']}"
        return words + (f", draws: {s['draws']}." if s["draws"] else ".")

    # ---- requests -----------------------------------------------------------------------

    async def call(self, request: dict) -> dict:
        op = request.get("op")
        if not self._score_asked:
            await self.load_score()
        if self._resume:
            self._resume = False
            if self._restore() and not self._left():
                # Back after a Core restart mid-game: her move, if it was hers.
                await self._play_her()
        if self._left():
            # Everybody got up long ago: a clean table, and the score stays.
            self.table.clear()
            self._stop()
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
        elif op == "end":
            if caller_id(request) != OWNER:
                return {**self.state(request), "error": "only the host ends a game"}
            if self.playing:
                self._stop()
                self.tell(f"The host ended the game of {self.name} half-way: nobody won.", False)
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
            await self._play_her()
        elif op is not None and op != "state":
            answer = self.extra(str(op), request)
            if answer is not None:
                await self._play_her()
                return answer
        return self.state(request)

    def _stop(self) -> None:
        """The game is over with no result: nothing is recorded, the seats stay."""
        self.plans = {}
        self.engine_moved = False
        self.on = False
        self.changed()

    async def _start(self, request: dict) -> dict:
        if caller_id(request) not in self.table.ids():
            return {**self.state(request), "error": "sit down first"}
        if self.playing:
            return {**self.state(request), "error": "a game is on"}
        problem = self.can_start(list(self.table.seats))
        if problem:
            return {**self.state(request), "error": problem}
        self.new_game(list(self.table.seats))
        self.plans = {}
        self.engine_moved = False
        self._recorded = False
        self.on = True
        self.changed()
        if self.table.seat(HER) is not None:
            others = [s.name for s in self.table.seats if s.id != HER]
            # One other player is "you and Nazar, one against one": "with you
            # and Nazar" at "the owner's table" read as more people, and she
            # opened a game of two with «кто из вас» (D166 live check).
            if len(others) == 1:
                start = f"A game of {self.name} starts: just you and {others[0]}, one against one."
                if self.table.seat(OWNER) is not None and self.score_words():
                    start += " " + self.score_words()
            else:
                start = (
                    f"A game of {self.name} starts at the owner's table: you and "
                    f"{', '.join(others)}, {len(others) + 1} players."
                )
            # She spoke of the owner as «противник … что он предложит» at the
            # start of durak (night run 2026-12-21, case C120): the people at
            # the table are spoken to, never about.
            self.tell(start + " " + TALK_TO_THEM, True)
        await self._play_her()
        return self.state(request)

    # ---- her moves and what she hears ------------------------------------------------------

    async def choose(
        self, view: dict, seat: str, legal: dict, plan_key: str = ""
    ) -> tuple[dict | None, bool]:
        """Her move for `seat` and whether the engine made it: her own model first.

        A seat with one possible move makes it; with several, her brain picks
        from `options` by `label`. The engine (`bot_move`, in a thread) moves
        only when her brain is out, answers badly twice, or Core is older.
        """
        key = plan_key or seat
        options = self.options(seat, legal)
        if len(options) == 1:
            return options[0], False
        ask = getattr(self.ctx, "choose_move", None) if self.ctx is not None else None
        if ask is not None and options:
            labels: dict[str, dict] = {}
            for option in options:
                name = self.label(option)
                labels[name if name not in labels else f"{name} #{len(labels) + 1}"] = option
            try:
                answer = await ask(
                    self.name,
                    self.position(view, seat),
                    list(labels),
                    plan=self.plans.get(key, ""),
                    difficulty=self.difficulty,
                )
            except Exception:  # noqa: BLE001 - an older Core, no permission, her brain away
                answer = None
            if answer and answer.get("move") in labels:
                self.plans[key] = str(answer.get("plan") or self.plans.get(key, ""))[:300]
                return labels[answer["move"]], False
        move = await asyncio.to_thread(self.bot_move, view, seat, legal)
        return move, True

    async def _her_moves(self) -> list[dict]:
        done: list[dict] = []
        for _ in range(MAX_HER_MOVES):
            if not self.playing or HER not in self.waiting():
                break
            legal = self.legal(HER)
            if not legal:
                break
            move, by_engine = await self.choose(self.view({HER}), HER, legal)
            if not move or not self.playing or HER not in self.waiting():
                break
            try:
                self.play(HER, move)
            except ValueError:
                break
            self.engine_moved = by_engine
            self.changed()
            done.append(move)
        return done

    async def _play_her(self) -> None:
        """Her moves after a change: at once with the engine; in the background with her brain.

        Her brain takes seconds a move (and a turn may hold several), so with
        it the caller gets the table back at once, waiting on her, and the
        page's poll shows her moves as they come ("... is thinking").
        """
        if getattr(self.ctx, "choose_move", None) is None:
            await self.after()
            return
        task = asyncio.get_running_loop().create_task(self.after())
        self._telling.add(task)
        task.add_done_callback(self._telling.discard)

    async def settled(self) -> None:
        """Wait until her moves and what she hears about them are done."""
        while self._telling:
            await asyncio.gather(*list(self._telling), return_exceptions=True)

    async def after(self) -> None:
        """Play her seat while the game waits on her, then tell her what happened."""
        async with self._her_turns:
            await self._after()

    async def _after(self) -> None:
        moves = await self._her_moves()
        if self.table.seat(HER) is None:
            return
        lines = [f"You {self.describe(m)}." for m in moves]
        ended, big = self.news()
        lines += ended
        plan = self.plans.get(HER, "")
        planned = bool(
            self.open_information and moves and plan and not self.engine_moved and not ended
        )
        if planned:
            lines.append(f"Your plan, as you chose: {plan}")
            # The ask goes last, after what the game adds (the score), and in
            # place of the react hint: she follows the last ask (D221).
            self._next_ask = self.plan_ask
        if lines:
            self.tell(
                f"At the {self.name} table: " + " ".join(lines),
                big or planned or (bool(moves) and self.rng.random() < CHAT_CHANCE),
            )

    async def _decide(self, request: dict) -> dict:
        view = request.get("view") if isinstance(request.get("view"), dict) else {}
        legal = request.get("legal") if isinstance(request.get("legal"), dict) else {}
        seat = str(request.get("seat") or "")
        if not view or not legal or not seat:
            return {"error": "nothing to decide"}
        host_key = f"{str(request.get('host') or 'a friend')[:40]}:{seat}"
        try:
            move, _ = await self.choose(view, seat, legal, plan_key=host_key)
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
            self.tell(
                f"At {host}'s {self.name} table the hand is over; you "
                + (f"won {won}." if won else "won nothing."),
                won > 0,
            )
        elif event == "game":
            self.tell(
                f"The {self.name} game at {host}'s table is over: "
                + str(request.get("outcome") or "")[:120],
                True,
            )

    def tell(self, text: str, speak: bool) -> None:
        """Let the companion on this Core know, in the background; quiet when no conversation runs."""
        ask, self._next_ask = getattr(self, "_next_ask", ""), ""
        if self.ctx is None:
            return
        try:
            task = asyncio.get_running_loop().create_task(self._tell(text, speak, ask))
        except RuntimeError:
            return
        self._telling.add(task)
        task.add_done_callback(self._telling.discard)

    async def _tell(self, text: str, speak: bool, ask: str = "") -> None:
        takes = inspect.signature(self.ctx.publish).parameters
        paced = (
            {"paced": True}
            if "paced" in takes or any(p.kind is p.VAR_KEYWORD for p in takes.values())
            else {}
        )
        if ask and speak:
            ask = f" {ask}"
        else:
            ask = f" {self.react_hint}" if speak else " Just keep it in mind; no need to answer."
        text = seat_words(text)
        try:
            await self.ctx.publish(
                text + ask, kind=self.name, ttl_s=60, requires_reply=speak, **paced
            )
        except RuntimeError:
            pass
