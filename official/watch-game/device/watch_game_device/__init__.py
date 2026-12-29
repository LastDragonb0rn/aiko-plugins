"""The part of «Watches you play» on the gaming PC: OBS, the game, the moments.

What the server part sends (`{"do": ...}`):

- `state`: answer with one;
- `install`: fetch our copy of OBS;
- `watch` (`games`, `game`): start OBS, let her see its picture, and watch the
  next game that comes to the front, or the one named. Said again while it
  watches, it only changes those two;
- `stop`: she stops seeing it, OBS is closed;
- `peek`: one small picture for the plugin's page.

What it answers (`{"event": ...}`):

- `state`: `step` (`missing`, `installing`, `off`, `starting`, `waiting`,
  `watching`, `problem`), `problem` (a code, `ObsError`), `game`, `progress`;
- `moment`: something happened; `kind` and `pictures`, oldest first, each
  with its age in seconds;
- `peek`: `picture`, or None.

Three pictures a second are taken while a game is in front. The last eight
seconds stay in memory and are never written to the disk.
"""

from __future__ import annotations

import asyncio
import base64
import io
import sys
import time
from collections import deque
from typing import Any

from aiko.device import NoPicture
from PIL import Image

from . import obs as obs_module
from .moments import Moments, small
from .obs import Obs, ObsError
from .windows import Desktop, Window, game_name

EVERY_S = 1 / 3
KEPT_S = 8.0
STREAM_W = 768
# The picture a moment ends with is wide: she reads bars and numbers in it.
WIDE_W = 1920
PEEK_W = 480
# How far back the pictures of a moment go, oldest first; the wide one is last.
AGES_S = (6.0, 3.0, 1.0)
# A window black for this long is not to be had as a window: its screen is taken.
BLACK_S = 3.0
# So is one that OBS does not list for this long.
UNLISTED_S = 10.0
BLACK = 6
# A picture asked for by her own look must come within this.
LOOK_S = 2.0
FIND_S = 1.0
RESTARTS = 2
# Core gone for less than this (a blink of the network) does not end the watching.
GRACE_S = 60.0


def is_black(jpeg: bytes) -> bool:
    image = Image.open(io.BytesIO(jpeg))
    image.draft("L", (96, 54))
    return image.convert("L").getextrema()[1] <= BLACK


class Watch:
    """Everything this PC does for the plugin."""

    def __init__(self, ctx, *, desktop: Desktop | None = None, make_obs=None):
        self.ctx = ctx
        self.desktop = desktop or Desktop()
        self._make_obs = make_obs or (lambda: Obs(obs_module.folder(ctx.data_dir)))
        self._loop = asyncio.get_running_loop()
        self.obs: Obs | None = None
        self.source = ctx.add_picture_source("obs", "OBS", self.read)
        self.games: list[dict[str, Any]] = []
        self.wanted = ""
        self.step = "off"
        self.problem = ""
        self.progress: float | None = None
        self.game = ""
        self.window: Window | None = None
        self._by_screen = False
        self._kept: deque[tuple[float, bytes]] = deque()
        self._installing: asyncio.Task | None = None
        self._watching: asyncio.Task | None = None
        # `watch` was asked for while OBS was still being fetched.
        self._then_watch = False
        self._leaving: asyncio.Task | None = None

    # ---- what she is shown -------------------------------------------------------

    def read(self, width: int) -> bytes:
        """The game now, for one of her looks. Called from the screen agent's thread."""
        asked = asyncio.run_coroutine_threadsafe(self.picture(width), self._loop)
        try:
            return asked.result(LOOK_S)
        except TimeoutError as e:
            asked.cancel()
            raise NoPicture("OBS does not answer") from e

    async def picture(self, width: int) -> bytes:
        """The game now. Raises `NoPicture`: never anything that is not the game."""
        if self.obs is None or self.window is None:
            raise NoPicture(
                "OBS is on and waits for a game to come to the front"
                if self.step == "waiting"
                else "OBS is not running"
            )
        self._must_be_there()
        try:
            jpeg = await self.obs.picture(width)
        except ObsError as e:
            raise NoPicture("OBS does not answer") from e
        self._must_be_there()  # it may have gone behind another window meanwhile
        if jpeg is None or is_black(jpeg):
            raise NoPicture("OBS gives a black picture of this game")
        return jpeg

    def _must_be_there(self) -> None:
        window = self.window and self.desktop.window(self.window.handle)
        if window is None:
            raise NoPicture("the game is closed")
        if window.minimized:
            raise NoPicture("the game is minimized")
        if self._by_screen:
            front = self.desktop.front()
            if front is None or front.handle != window.handle:
                raise NoPicture("another window is in front of the game")

    # ---- messages ----------------------------------------------------------------

    def state(self) -> dict[str, Any]:
        return {
            "event": "state",
            "step": self.step,
            "problem": self.problem,
            "game": self.game,
            "progress": self.progress,
            "supported": self.desktop.supported,
        }

    async def say(self, step: str, *, problem: str = "", progress: float | None = None) -> None:
        self.step, self.problem, self.progress = step, problem, progress
        await self.ctx.send(self.state())

    async def handle(self, message: dict[str, Any]) -> None:
        if self._leaving is not None:
            self._leaving.cancel()
            self._leaving = None
        do = message.get("do")
        if do == "state":
            await self.ctx.send(self.state())
        elif do == "install":
            if obs_module.installed(self.ctx.data_dir):
                # It may be running from that very folder: replacing it would break it.
                await self.ctx.send(self.state())
            else:
                self.install()
        elif do == "watch":
            self.games = [g for g in message.get("games") or [] if isinstance(g, dict)]
            self.wanted = str(message.get("game") or "")
            await self.watch()
        elif do == "stop":
            await self.stop()
        elif do == "peek":
            await self.ctx.send({"event": "peek", "picture": await self.peek()})

    async def hello(self) -> None:
        """At the start: say where this PC stands. A choice left by a crash is taken back."""
        await self.source.hide()
        await self.say(self._resting())

    def _resting(self) -> str:
        return "off" if obs_module.installed(self.ctx.data_dir) else "missing"

    async def peek(self) -> str | None:
        try:
            return base64.b64encode(await self.picture(PEEK_W)).decode("ascii")
        except NoPicture:
            return None

    # ---- fetching OBS --------------------------------------------------------------

    def install(self) -> None:
        if self._installing is None or self._installing.done():
            self._installing = asyncio.create_task(self._install())

    async def _install(self) -> None:
        def say(_what: str, progress: float | None) -> None:
            asyncio.run_coroutine_threadsafe(self.say("installing", progress=progress), self._loop)

        await self.say("installing", progress=0.0)
        try:
            await asyncio.to_thread(obs_module.install, self.ctx.data_dir, say)
        except Exception as e:  # noqa: BLE001 - said to the person as a problem
            self.ctx.log.warning(f"Watch game: OBS was not installed ({e})")
            self._then_watch = False
            code = e.code if isinstance(e, ObsError) else "download"
            await self.say("problem", problem=code)
            return
        await self.say("off")
        if self._then_watch:
            await self.watch()

    # ---- watching --------------------------------------------------------------------

    async def watch(self) -> None:
        if self._watching is not None and not self._watching.done():
            await self.ctx.send(self.state())
            return
        if not self.desktop.supported:
            await self.say("problem", problem="windows_only")
            return
        if not obs_module.installed(self.ctx.data_dir):
            # Its download needs the person's own yes: `install` is a separate message.
            busy = self._installing is not None and not self._installing.done()
            self._then_watch = busy
            await (self.ctx.send(self.state()) if busy else self.say("missing"))
            return
        self._then_watch = False
        self._watching = asyncio.create_task(self._watch())

    async def _watch(self) -> None:
        try:
            for left in reversed(range(RESTARTS + 1)):
                try:
                    await self._start_and_follow()
                except ObsError as e:
                    self.ctx.log.warning(f"Watch game: OBS stopped ({e.code}: {e})")
                    await self._close()
                    if not left or e.code == "start":
                        await self.source.hide()
                        await self.say("problem", problem=e.code)
                        return
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self.ctx.log.exception(f"Watch game: failed ({e!r})")
            await self._close()
            await self.source.hide()
            await self.say("problem", problem="lost")

    async def _start_and_follow(self) -> None:
        await self.say("starting")
        self.obs = self._make_obs()
        await self.obs.start()
        await self.source.show()
        await self.say("waiting")
        not_listed: tuple[int, float] | None = None
        while True:
            window, name = await self._next_game()
            # OBS does not list a window that is only just opening, and never
            # one that has no place in the taskbar: such a game's screen is taken.
            if not_listed is None or not_listed[0] != window.handle:
                not_listed = window.handle, time.monotonic()
            by_screen = time.monotonic() - not_listed[1] > UNLISTED_S
            try:
                await self._take(window, by_screen=by_screen)
            except ObsError as e:
                if e.code != "no_window":
                    raise
                await asyncio.sleep(FIND_S)
                continue
            not_listed = None
            if by_screen:
                self.ctx.log.info("Watch game: OBS does not list its window, taking its screen")
            self.game = name
            await self.say("watching")
            self.ctx.log.info(f"Watch game: watching {window.app}")
            try:
                await self._follow(window)
            finally:
                self.window, self.game = None, ""
                self._kept.clear()
            await self.say("waiting")

    async def _next_game(self) -> tuple[Window, str]:
        """The next window in front that is a game (the one asked for, when one was)."""
        while True:
            window = self.desktop.front()
            name = game_name(window, self.games)
            wanted = self.wanted.casefold()
            if window is not None and name and (not wanted or wanted in name.casefold()):
                return window, name
            if self.obs is None or not self.obs.running:
                raise ObsError("lost", "it closed")
            await asyncio.sleep(FIND_S)

    async def _take(self, window: Window, *, by_screen: bool) -> None:
        assert self.obs is not None
        if by_screen:
            await self.obs.capture_screen(*window.screen[:2])
        else:
            await self.obs.capture_window(window.title, window.app)
        self.window, self._by_screen = window, by_screen

    async def _follow(self, window: Window) -> None:
        """Take its pictures until it is closed, or another game comes to the front."""
        assert self.obs is not None
        moments = Moments()
        black_since: float | None = None
        while True:
            began = time.monotonic()
            now = self.desktop.window(window.handle)
            if now is None:
                return
            front = self.desktop.front()
            in_front = front is not None and front.handle == window.handle
            if not in_front and game_name(front, self.games) and front.app != window.app:
                return
            if in_front and not now.minimized:
                jpeg = await self.obs.picture(STREAM_W)
                black = jpeg is None or await asyncio.to_thread(is_black, jpeg)
                if black:
                    black_since = began if black_since is None else black_since
                    if began - black_since > BLACK_S and not self._by_screen:
                        self.ctx.log.info("Watch game: its window is black, taking its screen")
                        await self._take(now, by_screen=True)
                        black_since = None
                else:
                    black_since = None
                    await self._seen(jpeg, began, moments)
            elif not self.obs.running:
                raise ObsError("lost", "it closed")
            await asyncio.sleep(max(0.02, EVERY_S - (time.monotonic() - began)))

    async def _seen(self, jpeg: bytes, at: float, moments: Moments) -> None:
        self._kept.append((at, jpeg))
        while self._kept[0][0] < at - KEPT_S:
            self._kept.popleft()
        moment = moments.see(await asyncio.to_thread(small, jpeg), at)
        if moment is None:
            return
        try:
            wide = await self.picture(WIDE_W)
        except NoPicture:
            return
        pictures = [(at - when, old) for when, old in self._before(at)] + [(0.0, wide)]
        await self.ctx.send(
            {
                "event": "moment",
                "kind": moment.kind,
                "game": self.game,
                "pictures": [
                    {"age": round(age, 1), "jpeg": base64.b64encode(data).decode("ascii")}
                    for age, data in pictures
                ],
            }
        )

    def _before(self, at: float) -> list[tuple[float, bytes]]:
        """The kept pictures nearest to `AGES_S` ago, each once, oldest first."""
        found: list[tuple[float, bytes]] = []
        for age in AGES_S:
            near = min(self._kept, key=lambda kept: abs(at - age - kept[0]))
            if near not in found and near[0] < at:
                found.append(near)
        return found

    # ---- the end ---------------------------------------------------------------------

    async def _close(self) -> None:
        self.window, self.game = None, ""
        self._kept.clear()
        if self.obs is not None:
            # Let go of only once it is closed: a stop may cut this short and closes it again.
            await self.obs.close()
            self.obs = None

    async def stop(self) -> None:
        """Stop watching: her own choice of screen comes back, OBS closes."""
        self._then_watch = False
        task, self._watching = self._watching, None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await self.source.hide()
        await self._close()
        if self._installing is None or self._installing.done():
            await self.say(self._resting())

    def lost(self) -> None:
        """The connection to Core dropped; it is usually back in a moment."""

        async def later() -> None:
            await asyncio.sleep(GRACE_S)
            self._leaving = None
            await self.stop()

        if self._leaving is None:
            self._leaving = asyncio.create_task(later())

    async def leave(self) -> None:
        """The plugin is turned off, updated or removed: nothing of ours stays running."""
        if self._leaving is not None:
            self._leaving.cancel()
        if self._installing is not None:
            self._installing.cancel()
        await self.stop()


def register(ctx) -> None:
    watch = Watch(ctx)
    ctx.on_message(watch.handle)
    ctx.on_disconnect(watch.lost)
    ctx.on_unload(watch.leave)
    if sys.platform != "win32":
        ctx.log.info("Watch game: works on Windows only for now")
    # After `register`: Core takes messages once the part is loaded.
    ctx.starting = asyncio.get_running_loop().create_task(watch.hello())
