"""Watches you play: she sees the game as a stream through OBS (roadmap E35).

This part runs in Core. The other one (`device/`) runs on the PC with the
game: it keeps a copy of OBS of its own, finds the game's window and tells
when something has happened in it. Here:

- "let's play" (`get_ready_to_play`) starts it all, for any game, and "stop
  watching" stops it;
- a moment goes to `ctx.watch`: Core decides whether it is worth a word;
- the page: one button to set it up, what she sees now, how often she speaks.
  She changes these herself when asked (`change_game_watching`), with the
  place lit up on the page and a button there to take it back;
- the journal of matches (`journal.py`): every match she saw to its end is
  written down by itself, by game, unless the person turned that off;
- what the journal shows (`past.py`), counted by code: a word for her plan as a
  match begins, and one about the whole evening once the game is closed.

She presses nothing in a game. The first download of OBS waits for the
person's own press on the page.
"""

from __future__ import annotations

import asyncio
import base64
import json
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from aiko.sdk import DeviceUnavailable, Match, PluginContext, Sensor, is_owner

from .journal import PAGE as MATCHES_SHOWN
from .journal import Journal
from .past import Evening, maps, of_evening, shown

PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")
APP = "game"
TITLE = {
    "en": "Watches you play",
    "uk": "Дивиться, як ви граєте",
    "ru": "Смотрит, как вы играете",
    "es": "Mira cómo juega",
    "ja": "プレイを見守る",
}
PLACES = {
    "setup": {
        "en": "Set up",
        "uk": "Увімкнути",
        "ru": "Включить",
        "es": "Activar",
        "ja": "オンにする",
    },
    "talk": {
        "en": "How often hints come",
        "uk": "Як часто звучать підказки",
        "ru": "Как часто звучат подсказки",
        "es": "Con qué frecuencia hay consejos",
        "ja": "ヒントの頻度",
    },
    "auto": {
        "en": "Start with a game",
        "uk": "Починати разом із грою",
        "ru": "Начинать вместе с игрой",
        "es": "Empezar con el juego",
        "ja": "ゲームと同時に開始",
    },
    "journal": {
        "en": "Matches",
        "uk": "Матчі",
        "ru": "Матчи",
        "es": "Partidas",
        "ja": "試合",
    },
}
# What the plugin's card says; a step that is not here says nothing.
STATUS = {
    "installing": {
        "en": "Getting OBS",
        "uk": "Завантажується OBS",
        "ru": "Загружается OBS",
        "es": "Descargando OBS",
        "ja": "OBSをダウンロード中",
    },
    "starting": {
        "en": "Starting OBS",
        "uk": "Запускається OBS",
        "ru": "Запускается OBS",
        "es": "Iniciando OBS",
        "ja": "OBSを起動中",
    },
    "waiting": {
        "en": "Waiting for a game",
        "uk": "Чекаємо на гру",
        "ru": "Ждём игру",
        "es": "Esperando un juego",
        "ja": "ゲームを待っています",
    },
    "watching": {
        "en": "Watching the game",
        "uk": "Іде перегляд гри",
        "ru": "Идёт просмотр игры",
        "es": "Viendo el juego",
        "ja": "ゲームを見ています",
    },
    "problem": {
        "en": "Cannot watch: open the page to see why",
        "uk": "Не виходить дивитися: причина на сторінці",
        "ru": "Посмотреть не вышло: причина на странице",
        "es": "No se puede ver: el motivo está en la página",
        "ja": "見られません。理由はページにあります",
    },
}
TALKS = ("rare", "normal", "often")
# Steps in which OBS runs or is about to.
ON = ("starting", "waiting", "watching")

READY_S = 25.0
PEEK_S = 3.0
EVERY_S = 3.0
# With no game for this long the waiting ends.
IDLE_S = 10 * 60.0
# «Enough» holds for a game until it has been away for this long: every switch to
# another window looks like leaving it.
LEFT_S = 10 * 60.0
# OBS does not come back by itself sooner than this after it was last beside a game: both
# times it did, seconds later, the game was at 30 frames a second soon after (WG30).
REST_S = 8 * 60.0
# The game has been closed for this long: the evening is over.
EVENING_S = 2 * 60.0
# No more matches than this are counted.
COUNTED = 100
EVENING = """The person has just stopped playing {game}. Say one or two short sentences \
about their evening, at most 35 words, in your own manner and in the language you two speak: \
how it went. A win deserves praise, a poor evening a friendly tease. \
Speak to them, not about them. Use only these facts, counted from their journal, and add none; \
no list, no more than two numbers, and do not name the game:
{facts}"""

# OBS asks nicely first and is ended by force a few seconds later.
CLOSE_S = 20.0

PROBLEMS = {
    "disk": "there is not enough free space on the disk for OBS",
    "download": "OBS could not be downloaded",
    "changed": "the OBS file was not the one the project published, so it was thrown away",
    "start": "OBS did not start",
    "lost": "OBS closed by itself",
    "windows_only": "this works on Windows only for now",
    "no_pc": "the Aiko app is not open on the computer with the game",
    "eyes_off": "seeing the screen is turned off in the settings",
}


class GameWatching:
    """What Core's side knows and does."""

    def __init__(self, ctx: PluginContext, clock=time.monotonic, wall=time.time):
        self._ctx = ctx
        self._clock, self._wall = clock, wall
        # When OBS was last beside a game, for the next run too: an update closes it.
        self._beside = Path(ctx.data_dir) / "beside"
        self._file = Path(ctx.data_dir) / "settings.json"
        saved = self._load()
        self.auto = bool(saved.get("auto"))
        self.keeps = bool(saved.get("journal", True))
        self.journal = Journal(Path(ctx.data_dir) / "matches")
        self.step = "no_pc"
        self.problem = ""
        self.game = ""
        self.progress: float | None = None
        # She was asked to watch, and nobody has said "enough" since.
        self.wanted = False
        # What she changed last by voice: the page offers to take it back.
        self.changed: dict[str, Any] | None = None
        self._params: Any = None
        self._ours = False
        self._idle_since: float | None = None
        # The person stopped her during this game: it does not start her again.
        self._not_this = ""
        self._left_at: float | None = None
        # Her eyes were found off the game at the last tick, not by this plugin.
        self._eyes_left = False
        self._news = asyncio.Event()
        self._peek: asyncio.Future[str | None] | None = None
        self._moment: asyncio.Task | None = None
        self._evening = Evening(clock)
        self._word: asyncio.Task | None = None

    # ---- the settings ---------------------------------------------------------------

    def _load(self) -> dict[str, Any]:
        try:
            saved = json.loads(self._file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return saved if isinstance(saved, dict) else {}

    def _save(self) -> None:
        self._file.parent.mkdir(parents=True, exist_ok=True)
        new = self._file.with_suffix(".new")
        new.write_text(json.dumps({"auto": self.auto, "journal": self.keeps}), encoding="utf-8")
        new.replace(self._file)

    def _note_beside(self) -> None:
        self._beside.parent.mkdir(parents=True, exist_ok=True)
        self._beside.write_text(str(self._wall()), encoding="utf-8")

    @property
    def _rests(self) -> bool:
        """Whether OBS was beside a game a moment ago."""
        try:
            return 0 <= self._wall() - float(self._beside.read_text(encoding="utf-8")) < REST_S
        except (OSError, ValueError):
            return False

    def value(self, setting: str) -> Any:
        return {"auto": self.auto, "journal": self.keeps}.get(setting, self._ctx.watch.talk)

    async def change(self, setting: str, value: Any, *, by_voice: bool = False) -> None:
        """Change `talk`, `auto` or `journal`. Raises `ValueError` for anything else."""
        before = self.value(setting)
        if setting == "auto" and isinstance(value, bool):
            self.auto = value
            self._save()
        elif setting == "journal" and isinstance(value, bool):
            self.keeps = value
            self._save()
        elif setting == "talk" and value in TALKS:
            await self._ctx.watch.set_talk(value)
        else:
            raise ValueError(f"no such setting: {setting} = {value!r}")
        if not by_voice:
            self.changed = None
        elif before != value:
            self.changed = {"setting": setting, "from": before, "to": value}

    async def undo(self) -> None:
        if self.changed:
            await self.change(self.changed["setting"], self.changed["from"])

    # ---- the matches ------------------------------------------------------------------

    def on_match(self, match: Match) -> None:
        if self.keeps:
            kept = self.journal.add(match)
            self._ctx.log.info(f"Watch game: match {kept['id']} of {match.game} is in the journal")
            self._evening.played(match.game)

    def _of(self, game: str) -> list[dict[str, Any]]:
        """A game's matches as they are counted: the oldest first."""
        return self.journal.last(game, COUNTED)[::-1]

    def past(self, game: str, known: Mapping[str, str]) -> str:
        """What earlier matches show, for her plan of the one that begins."""
        said = shown(self._of(game), known) if self.keeps else ""
        self._ctx.log.info(f"Watch game: {said.count(chr(10)) + 1 if said else 0} facts for the plan")
        return said

    async def say_of_evening(self, game: str) -> None:
        """One word about the evening, once the game is closed."""
        facts = of_evening(self._of(game)) if self.keeps else ""
        if not facts:
            return
        try:
            words = await self._ctx.think(EVENING.format(game=game, facts=facts), as_her=True)
            told = bool(words.strip()) and await self._ctx.tell_owner(words.strip())
        except Exception as e:  # noqa: BLE001 - an extra, never worth a fault
            self._ctx.log.warning(f"Watch game: no word about the evening ({e!r})")
            return
        self._ctx.log.info(f"Watch game: a word about the evening -> {'told' if told else 'not told'}")

    def matches(self, game: str = "", most: int = MATCHES_SHOWN, skip: int = 0) -> dict[str, Any]:
        """The journal for the page: the games there are, and some of one's matches, newest first."""
        games = self.journal.games()
        shown = game if game in games else next(iter(games), "")
        return {
            "games": [{"name": name, "matches": n} for name, n in games.items()],
            "game": shown,
            "matches": self.journal.last(shown, most, skip) if shown else [],
        }

    def _asked_matches(self, request: dict[str, Any]) -> dict[str, Any]:
        return self.matches(
            str(request.get("game") or ""),
            int(request.get("most") or MATCHES_SHOWN),
            int(request.get("skip") or 0),
        )

    # ---- the PC with the game ---------------------------------------------------------

    async def _send(self, message: dict[str, Any]) -> bool:
        try:
            await self._ctx.device.send(message)
        except DeviceUnavailable:
            await self._now("no_pc")
            return False
        return True

    async def on_connection(self, connected: bool) -> None:
        if not connected:
            await self._now("no_pc")
        elif self.wanted:
            await self.start(self._params)
        else:
            await self._send({"do": "state"})

    async def on_message(self, message: dict[str, Any]) -> None:
        event = message.get("event")
        if event == "state":
            self.progress = message.get("progress")
            about = str(message.get("about") or "")[:120]
            if message.get("step") != self.step:
                self._ctx.log.info(
                    f"Watch game: the PC says {message.get('step')} {message.get('problem') or ''}"
                    f"{message.get('game') or ''}{f' ({about})' if about else ''}"
                )
            await self._now(
                str(message.get("step") or "off"),
                problem=str(message.get("problem") or ""),
                game=str(message.get("game") or ""),
            )
        elif event == "peek":
            if self._peek is not None and not self._peek.done():
                self._peek.set_result(message.get("picture"))
        elif event == "moment" and self.step == "watching":
            # One at a time: a moment that came while she still looks at another is old news.
            if self._moment is None or self._moment.done():
                self._moment = asyncio.create_task(self._look(message))

    async def _look(self, message: dict[str, Any]) -> None:
        try:
            pictures = [
                (base64.b64decode(p["jpeg"]), float(p["age"])) for p in message["pictures"]
            ]
            said = await self._ctx.watch.moment(pictures)
        except Exception as e:  # noqa: BLE001 - one look lost, the watching goes on
            self._ctx.log.warning(f"Watch game: a moment was lost ({e!r})")
            return
        self._ctx.log.info(
            f"Watch game: a moment ({message.get('kind')}) -> {'said' if said else 'silent'}"
        )

    async def _now(self, step: str, *, problem: str = "", game: str = "") -> None:
        """The PC is at another step: tell Core's eyes, the card and whoever waits."""
        if "watching" in (step, self.step):
            self._note_beside()
        self.step, self.problem, self.game = step, problem, game
        self._idle_since = self._clock() if step == "waiting" else None
        if step == "watching":
            why = await self._ctx.watch.start(game, params=self._params)
            self._ours = not why
            self._params = None  # the next game may come long after that conversation
            if why:
                self.problem = "eyes_off"
                self._ctx.log.warning(f"Watch game: {why}")
        else:
            await self.let_go()
        if step == "problem":
            self.wanted = False
        self._ctx.set_status(
            STATUS.get(step, ""),
            progress=self.progress if step == "installing" else None,
            error=step == "problem",
        )
        # The one step a person has to take themselves.
        self._ctx.set_next_step(APP if step == "missing" else "")
        self._news.set()

    async def let_go(self) -> None:
        """She stops watching, if it was this plugin that had her watch."""
        if self._ours:
            self._ours = False
            await self._ctx.watch.stop()

    # ---- start and stop ------------------------------------------------------------------

    async def start(self, params: Any = None, game: str = "") -> bool:
        """Have OBS on and the next game watched. False when the PC is not there."""
        self.wanted, self._params, self._not_this = True, params, ""
        return await self._send(
            {"do": "watch", "games": self._ctx.screen.games, "game": game}
        )

    async def stop(self, by: str) -> None:
        self._ctx.log.info(f"Watch game: stopped by {by}, the PC was at {self.step}")
        self.wanted, self._params = False, None
        self._not_this = (self._ctx.screen.playing or {}).get("name") or self.game
        self._left_at = None
        await self._send({"do": "stop"})

    async def until(self, steps: tuple[str, ...], timeout: float) -> bool:
        """Wait for one of `steps`; False when it did not come in time."""
        ends = self._clock() + timeout
        while self.step not in steps:
            self._news.clear()
            try:
                await asyncio.wait_for(self._news.wait(), ends - self._clock())
            except TimeoutError:
                return False
        return True

    async def tick(self) -> None:
        """Every few seconds: start with a game when the person chose so, close an idle OBS."""
        playing = (self._ctx.screen.playing or {}).get("name") or ""
        if self.step == "watching":
            self._note_beside()
        if self._not_this and playing != self._not_this:
            now = self._clock()
            self._left_at = now if self._left_at is None else self._left_at
            if playing or now - self._left_at > LEFT_S:
                self._not_this = ""
        else:
            self._left_at = None
        # With OBS off only the window in front is known, and a glance away is no end.
        away = LEFT_S if self._not_this else EVENING_S
        if game := self._evening.over(bool(playing) or self.step == "watching", away):
            self._word = asyncio.create_task(self.say_of_evening(game))
        # «Stop watching» over her orb ends only Core's looks: OBS has to go too.
        # Twice in a row, since her eyes blink when the settings are saved.
        left, self._eyes_left = self._eyes_left, self._ours and not self._ctx.watch.game
        if left and self._eyes_left:
            self._eyes_left = False
            self._ctx.log.info("Watch game: she was told elsewhere to stop looking, closing OBS")
            await self.stop("the switch of her looks")
        elif (
            self.auto
            and playing
            and not self._not_this
            and self.step == "off"
            and not self._rests
        ):
            self._ctx.log.info("Watch game: a game is in front, starting")
            await self.start()
        elif self._idle_since is not None and self._clock() - self._idle_since > IDLE_S:
            self._ctx.log.info("Watch game: no game for a while, no longer waiting")
            self._idle_since = None
            await self.stop("the wait for a game")

    # ---- the page --------------------------------------------------------------------------

    async def peek(self) -> str | None:
        """What she sees now, small, for the page."""
        if self.step != "watching":
            return None
        if self._peek is None or self._peek.done():
            self._peek = asyncio.get_running_loop().create_future()
            if not await self._send({"do": "peek"}):
                self._peek.cancel()
                return None
        try:
            return await asyncio.wait_for(asyncio.shield(self._peek), PEEK_S)
        except TimeoutError:
            self._peek.cancel()
            return None

    def view(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "problem": self.problem or ("" if self._ctx.watch.ready else "eyes_off"),
            "game": self.game,
            "progress": self.progress,
            "pc": self._ctx.device.pc_name,
            "talk": self._ctx.watch.talk,
            "auto": self.auto,
            "journal": self.keeps,
            "journal_version": self.journal.version,
            "changed": self.changed,
        }

    async def call(self, request: dict[str, Any]) -> dict[str, Any]:
        """What the page asks."""
        op = request.get("op", "state")
        if op == "install":
            # The press on the button is the yes; she starts once OBS is there.
            if await self._send({"do": "install"}):
                await self.start()
        elif op == "start":
            await self.start()
        elif op == "stop":
            await self.stop("the page")
        elif op == "set":
            await self.change(str(request.get("setting")), request.get("value"))
        elif op == "undo":
            await self.undo()
        elif op == "peek":
            return {**self.view(), "picture": await self.peek()}
        elif op == "matches":
            return self._asked_matches(request)
        elif op == "forget_match":
            try:
                self.journal.forget(int(request["id"]))
            except ValueError:
                pass  # two pages open: it is gone already, as wished
            return self._asked_matches(request)
        elif op == "forget_game":
            self.journal.forget_game(str(request["game"]))
            return self.matches()
        return self.view()


class Keeper(Sensor):
    """Runs with no conversation too: a game may start long before a word is said."""

    name = "watch-game"
    always = True

    def __init__(self, watching: GameWatching):
        self._watching = watching

    async def run(self, ctx: PluginContext) -> None:
        while True:
            try:
                await self._watching.tick()
            except Exception as e:  # noqa: BLE001 - the next tick tries again
                ctx.log.warning(f"Watch game: {e!r}")
            await asyncio.sleep(EVERY_S)


def _installed(ctx: PluginContext, game: str) -> str:
    """The installed game's own name for what the person said, or ""."""
    said = game.strip().casefold()
    names = [str(g.get("name") or "") for g in ctx.screen.games]
    return next((n for n in names if said and said == n.casefold()), "")


def register(ctx: PluginContext) -> None:
    watching = GameWatching(ctx)

    async def _show(params, place: str) -> dict[str, Any]:
        return await ctx.open_app(params, APP, place=place)

    async def _start(who, game: str) -> str:
        """Have OBS on and the game watched; the step the PC is at then."""
        # What was known before may be old: the PC says anew where it stands. Not while
        # it is at it: its «watching» was put back to «starting», and the PC's next word
        # waited behind the first look until she said that OBS had not started (WG29).
        if not ctx.device.connected:
            watching.step = "no_pc"
        elif watching.step not in ON:
            watching.step = "starting"
        if await watching.start(who, _installed(ctx, game)):
            await watching.until(("waiting", "watching", "missing", "problem", "installing"), READY_S)
        return watching.step

    async def instead_of_core(who, game: str) -> dict[str, Any] | None:
        """She was asked to watch a game and called Core's own tool (WG28)."""
        if not is_owner(who) or not ctx.watch.ready:
            return None
        step = await _start(who, game)
        ctx.log.info(f"Watch game: asked to watch {game!r} -> {step} {watching.problem}")
        if step == "watching":
            return {"watching": True, "game": watching.game}
        if step in ("waiting", "starting"):
            return {"watching": True, "note": "you see the game through OBS in a minute or two"}
        watching.wanted = False  # Core watches its own way: OBS is not to join later
        return None

    async def get_ready_to_play(params, game: str = ""):
        """Get ready to watch the user play: start OBS and see their game through it.

        Call it at once, before a word, whenever they are off to play or want
        you to watch: "пойдём играть", "погнали играть", "пошли в X", "я сел
        играть", "включи OBS", "следи за игрой", "смотри, как я играю", "let's play". They mean a
        game on their computer, any game: do not ask which one, and neither
        offer nor start games of your own (party_games, cities, cards). Use it
        instead of watch_game. You press nothing in the game.

        Args:
            game: The game's full name if they named one, else empty.
        """
        if not is_owner(params):
            await params.result_callback({"error": "only your owner can start this"})
            return
        if not ctx.watch.ready:
            await params.result_callback({"ready": False, "why": PROBLEMS["eyes_off"]})
            return
        step = await _start(params, game)
        ctx.log.info(f"Tool: get ready to play -> {step} {watching.problem}")
        if step == "watching":
            answer = {"ready": True, "watching": watching.game}
        elif step == "waiting" and watching.game:
            answer = {
                "ready": True,
                "note": f"you will see {watching.game} soon, within a minute or so at the most: "
                "say just that. Do not start it again.",
            }
        elif step == "waiting":
            answer = {
                "ready": True,
                "note": "OBS joins by itself a minute or two after the game has started, "
                "so that it does not slow the start. "
                + (
                    f'Now start it: open_on_pc("{game.strip()}").'
                    if game.strip()
                    else "If you know which game they want, start it with open_on_pc; else they start it."
                ),
            }
        elif step == "starting":
            # Said to have failed after 25 seconds, it came four seconds later (WG29).
            answer = {
                "ready": True,
                "note": "OBS is starting, you see the game through it in half a minute. "
                "Do not say that it failed or is slow.",
            }
        elif step == "missing":
            opened = await _show(params, "setup")
            answer = {
                "ready": False,
                "why": "OBS is not set up yet; it needs one press from them on the page"
                + (
                    " you have just opened."
                    if opened.get("opened")
                    else ": Aiko app, Apps, Watches you play."
                ),
            }
        elif step == "installing":
            answer = {"ready": False, "why": "OBS is still being downloaded; it starts by itself."}
        else:
            why = PROBLEMS.get(watching.problem or step, "OBS is taking too long to start")
            answer = {"ready": False, "why": why}
        await params.result_callback(answer)

    async def stop_watching_play(params):
        """Stop watching the user play and close OBS.

        Call it only for words about watching: "stop watching my game", «перестань смотреть», «не
        смотри», «хватит смотреть»: to say that you stop does not stop anything. A
        bare «хватит», «стоп» or "enough" is about your talking, not about this.
        """
        if not is_owner(params):
            await params.result_callback({"error": "only your owner can stop this"})
            return
        await watching.stop("her tool")
        closed = await watching.until(("off", "missing", "no_pc", "problem"), CLOSE_S)
        ctx.log.info(f"Tool: stop watching play -> {watching.step}")
        if closed and watching.step != "no_pc":
            await params.result_callback({"watching": False, "obs": "closed"})
        else:
            await params.result_callback(
                {"watching": False, "obs": "not known to be closed: say so, do not say it is off"}
            )

    async def change_game_watching(params, setting: str, value: str = ""):
        """Open the page of watching games and change a setting on it for the user.

        Use it for "talk less while I play", "give me more hints" and "start
        by yourself when I open a game" («подсказывай почаще», «пореже»), always
        instead of talk_in_games, and for "do not write my matches down" and
        "show me the journal of matches". The page
        opens with the change lit up, and they can take it back there.

        Args:
            setting: "talk" for how often you speak up, "auto" for starting by
                yourself with a game, "journal" for keeping their matches, or
                "" to only show the page.
            value: For talk: "rare", "normal" or "often". For auto and journal:
                "on" or "off", or "" to only show that place.
        """
        if not is_owner(params):
            await params.result_callback({"error": "only your owner changes that"})
            return
        setting, said = setting.strip().lower(), value.strip().lower()
        change = bool(setting and (said or setting != "journal"))
        if change:
            new: Any = {"on": True, "off": False}.get(said, said) if setting != "talk" else said
            try:
                await watching.change(setting, new, by_voice=True)
            except ValueError as e:
                await params.result_callback({"error": str(e)})
                return
        opened = await _show(params, setting if setting in PLACES else "")
        await params.result_callback(
            {
                **({"changed": setting, "to": said} if change else {}),
                "page": "open" if opened.get("opened") else opened.get("error", "not opened"),
                "note": "say it in one short line",
            }
        )

    async def look_in_match_journal(params, game: str = "", count: int = 10):
        """Read the journal of the matches the user played while you watched.

        For "how did I play this week", "what was my best match", "which map
        do I do well on" («как я сыграл», «какой был лучший матч»). Say only
        what is written there, and out of how many matches; few matches prove
        nothing. `counted` is worked out already: go by it, count nothing yourself.

        Args:
            game: The game's name from `games`, or empty for all.
            count: How many of the last matches, up to 50.
        """
        if not is_owner(params):
            await params.result_callback({"error": "only your owner's own matches are here"})
            return
        games = watching.journal.games()
        named = next((g for g in games if g.casefold() == game.strip().casefold()), "")
        found = watching.journal.last(named, min(50, max(1, int(count))))
        about = named or next(iter(games), "")
        kept = watching._of(about)
        last = of_evening(kept)
        counted = [last and f"The last evening:\n{last}", *maps(kept), shown(kept, {})]
        await params.result_callback(
            {
                "games": games,
                "matches": [
                    {**m, "ended": time.strftime("%Y-%m-%d %H:%M", time.localtime(m["ended"]))}
                    for m in found
                ],
                "counted": {about: [text for text in counted if text]} if about else {},
                **({} if watching.keeps else {"note": "keeping matches is turned off"}),
            }
        )

    async def correct_match_journal(
        params, field: str, value: str = "", match_id: int = 0, forget: bool = False
    ):
        """Put right, or delete, a match in the journal when the user asks for it.

        "The last match was a second place, not fifth", "we landed at the
        lake", "strike that match out" («исправь: место второе», «удали этот
        матч»). Never on your own guess.

        Args:
            field: What to change, by its name in the journal ("place", "map",
                "result"); empty when the match is deleted.
            value: The right value, short; empty clears it.
            match_id: The match's id from look_in_match_journal, 0 for the last one.
            forget: True to delete the whole match; it cannot be brought back.
        """
        if not is_owner(params):
            await params.result_callback({"error": "only your owner changes that"})
            return
        try:
            if forget:
                answer = {"deleted": watching.journal.forget(int(match_id))}
            else:
                answer = {"now": watching.journal.correct(int(match_id), field, value)}
        except ValueError as e:
            answer = {"error": str(e)}
        await params.result_callback(answer)

    ctx.add_tool(look_in_match_journal)
    ctx.add_tool(correct_match_journal)
    ctx.on_match(watching.on_match)
    ctx.add_match_past(watching.past)
    ctx.on_watch_request(instead_of_core)
    ctx.add_tool(get_ready_to_play)
    ctx.add_tool(stop_watching_play)
    ctx.add_tool(change_game_watching)
    ctx.add_app(APP, TITLE, PAGE, watching.call, places=PLACES)
    ctx.add_sensor(Keeper(watching))
    ctx.device.on_message(watching.on_message)
    ctx.device.on_connection(watching.on_connection)
    ctx.on_unload(watching.let_go)
