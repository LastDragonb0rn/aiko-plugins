"""Her game body, from Core's side: start, follow and stop a game she plays herself.

The brain stays where it is (her own model, deciding what to say and what to
do). The body is Lumine 2: given a game and a task in words, it plays from
the screen with keyboard and mouse, five steps a second, and now and then
writes down what it is thinking. So being asked to play Cyberpunk and finish
a mission becomes `play_game("cyberpunk", "Progress through the current
mission")`, and what the body thinks along the way comes back to her as quiet
notes, with an occasional turn of her own to talk about it.

Pieces:

- the plugin's device part on the gaming PC (`device/game_body_device`), run
  by the desktop app there, installs the Lumine 2 client and runs it;
- the Lumine 2 server is `server_url`, or a game pod rented for the occasion
  (`pod.py`) and ended after she stops;
- this class ties them together and tells the conversation how it goes.

One game at a time, like one pair of hands.
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from aiko.sdk import DeviceUnavailable, Priority

# How often the game pod's heartbeat is touched while it is wanted.
BEAT_EVERY_S = 60.0

# A thought older than this is not worth a turn of her own.
THOUGHT_TTL_S = 20.0

# Thoughts kept for the card in the app.
LOG_SIZE = 50

# Reports waiting for a conversation to hear them; older ones are dropped.
QUEUE_SIZE = 50


@dataclass
class BodyLog:
    """What she is doing with her body."""

    state: str = "idle"  # idle | starting | playing | stopping
    game: str = ""
    task: str = ""
    since: float = 0.0
    error: str = ""
    progress: str = ""
    thoughts: deque = field(default_factory=lambda: deque(maxlen=LOG_SIZE))


@dataclass(frozen=True)
class Report:
    """One thing to tell the conversation (`BodyReports` publishes it)."""

    text: str
    priority: Priority
    reply: bool = True
    ttl_s: float | None = None
    game: str = ""


class GameBody:
    """One body, shared by every conversation."""

    def __init__(self, ctx: Any, pod: Any, *, clock: Callable[[], float] = time.monotonic):
        """Set up.

        Args:
            ctx: The plugin's `PluginContext`: its config, device and status.
            pod: The game pod (`pod.GamePod`), used when `server_url` is empty.
            clock: Injectable for tests.
        """
        self._ctx = ctx
        self._device = ctx.device
        self._pod = pod
        self._clock = clock
        self.log = BodyLog()
        # What the gaming PC last said of itself (its `state` event).
        self.pc: dict[str, Any] = {}
        self.reports: asyncio.Queue[Report] = asyncio.Queue(maxsize=QUEUE_SIZE)
        self._last_comment = 0.0
        self._bring_up: asyncio.Task | None = None
        self._keeper: asyncio.Task | None = None
        self._idle_since: float | None = None
        self._device.on_message(self.receive)
        self._device.on_connection(self.connection)

    @property
    def config(self) -> Any:
        return self._ctx.config

    # ---- what she can do ---------------------------------------------------------

    def games(self) -> list[dict[str, Any]]:
        """The games the gaming PC's client has prompts for."""
        return list(self.pc.get("games") or [])

    def unavailable(self) -> str:
        """Why she cannot play right now, or an empty string."""
        if not self._device.connected:
            return (
                "the desktop app on the gaming PC is not connected, or does not let "
                "plugins use that PC"
            )
        if self.pc.get("installing"):
            return "the game client is still being installed on the gaming PC"
        if not self.pc.get("installed"):
            return (
                "the game client is not installed on the gaming PC yet; "
                "the owner presses Install on the plugin's card in the app"
            )
        if not self.games():
            return "the game client on the gaming PC has no game prompts"
        if not self.config.server_url.strip() and not self._pod.available:
            return "no Lumine 2 server is set and no RunPod key is set in Core"
        return ""

    async def play(self, game: str, task: str) -> dict[str, Any]:
        """Start playing. Returns at once; the start goes on in the background.

        Args:
            game: Which game, a key the PC listed or part of one.
            task: What to do in it, in English; empty keeps the game's own.

        Returns:
            What to tell her: started (and how long it may take), or why not.
        """
        problem = self.unavailable()
        if problem:
            return {"playing": False, "reason": problem}
        match = self._find(game)
        if match is None:
            return {
                "playing": False,
                "reason": f"unknown game '{game}'",
                "known_games": [g.get("key") for g in self.games()],
            }
        if self._bring_up is not None and not self._bring_up.done():
            self._bring_up.cancel()
        self.log.state = "starting"
        self.log.game = str(match.get("key"))
        self.log.task = task.strip() or str(match.get("task") or "")
        self.log.since = self._clock()
        self.log.error = ""
        self._idle_since = None
        self._show()
        self._bring_up = asyncio.create_task(self._start(self.log.game, task.strip()))
        server = self.config.server_url.strip() or self._pod.url
        return {
            "playing": "starting",
            "game": self.log.game,
            "task": self.log.task,
            "note": (
                "the game must already be open on the gaming PC"
                + ("" if server else "; the game pod is starting, which takes several minutes")
            ),
        }

    async def stop(self, because: str = "asked") -> dict[str, Any]:
        """Stop playing. The game pod stays up a while, in case she plays again."""
        if self._bring_up is not None and not self._bring_up.done():
            self._bring_up.cancel()
        if self.log.state == "idle":
            return {"playing": False, "note": "she was not playing"}
        self.log.state = "stopping"
        self._show()
        try:
            await self._device.send({"do": "stop"})
        except DeviceUnavailable as e:
            self._ended(f"the gaming PC is gone ({e})")
        self._ctx.log.info(f"Game body: stopping ({because})")
        return {"playing": False, "game": self.log.game}

    async def end_pod(self, because: str) -> None:
        """Stop playing and end the game pod now, not after the idle time."""
        if self.log.state != "idle":
            await self.stop(because)
        await asyncio.to_thread(self._pod.stop, because)

    async def install(self) -> str:
        """Ask the gaming PC to install the client; what to show the person."""
        if self.pc.get("installed"):
            return "The game client is already installed on the gaming PC."
        try:
            await self._device.send({"do": "install"})
        except DeviceUnavailable as e:
            return f"Cannot reach the gaming PC: {e}"
        return "Installing on the gaming PC; the progress shows here."

    async def unload(self) -> None:
        """This copy of the plugin is going away: stop playing, stop beating."""
        for task in (self._bring_up, self._keeper):
            if task is not None:
                task.cancel()
        if self.log.state != "idle":
            await self.stop("the plugin was reloaded")

    # ---- starting ----------------------------------------------------------------

    def _find(self, name: str) -> dict[str, Any] | None:
        wanted = name.strip().lower().replace(" ", "_")
        games = self.games()
        for game in games:
            if str(game.get("key", "")).lower() == wanted:
                return game
        hits = [g for g in games if wanted and wanted in str(g.get("key", "")).lower()]
        hits.sort(key=lambda g: (not str(g.get("key", "")).lower().endswith("_en"), g.get("key")))
        return hits[0] if hits else None

    async def _start(self, game: str, task: str) -> None:
        config = self.config
        try:
            server = config.server_url.strip()
            if not server:
                self._keep_pod()
                loop = asyncio.get_running_loop()

                def say(line: str) -> None:
                    self.log.progress = line
                    self._ctx.log.info(f"Game body: {line}")
                    loop.call_soon_threadsafe(self._show)

                server = await asyncio.to_thread(self._pod.ensure, config, say)
            await self._device.send(
                {
                    "do": "play",
                    "game": game,
                    "task": task,
                    "server": server,
                    "monitor": config.monitor,
                }
            )
        except asyncio.CancelledError:
            raise
        except (DeviceUnavailable, RuntimeError) as e:
            self._ctx.log.warning(f"Game body: could not start {game} ({e})")
            self._ended(str(e) or "could not start")
            self._tell(f"[body] Could not start playing {game}: {e}", Priority.NORMAL)

    # ---- what the gaming PC reports ---------------------------------------------------

    def connection(self, connected: bool) -> Any:
        """The device part started on the gaming PC, or went away."""
        if connected:
            return self._device.send({"do": "state"})
        self.pc = {}
        if self.log.state != "idle":
            self._ended("the gaming PC disconnected")
            self._tell("[body] You stopped playing: the gaming PC disconnected", Priority.NORMAL)
        return None

    def receive(self, message: dict[str, Any]) -> None:
        """A report from the device part."""
        event = message.get("event")
        if event == "state":
            self.pc = message
        elif event == "started":
            self.log.state = "playing"
            self.log.task = str(message.get("task") or self.log.task)
            self.log.progress = ""
            self._ctx.log.info(f"Game body: playing {message.get('game')}: {self.log.task}")
            self._tell(
                f"[body] You are now playing {message.get('game')} yourself. Task: {self.log.task}",
                Priority.NORMAL,
            )
        elif event == "thought":
            text = str(message.get("text") or "").strip()
            if text:
                self.log.thoughts.append({"at": time.time(), "text": text})
                self._thought(text)
        elif event == "error" and message.get("during") == "install":
            pass
        elif event in ("stopped", "error"):
            if event == "error":
                reason = str(message.get("error") or "the game client failed")
            elif message.get("asked"):
                reason = ""
            else:
                output = str(message.get("output") or "").strip().splitlines()
                reason = "the game client ended by itself" + (f": {output[-1]}" if output else "")
            was = self.log.state
            self._ended(reason)
            if was != "idle":
                if reason:
                    self._ctx.log.warning(f"Game body: {reason}")
                    self._tell(f"[body] You stopped playing: {reason}", Priority.NORMAL)
                else:
                    self._tell("[body] You stopped playing.", Priority.LOW, reply=False)
        self._show()

    def _thought(self, text: str) -> None:
        now = self._clock()
        if now - self._last_comment >= self.config.comment_every_s:
            self._last_comment = now
            self._tell(f"[body] While playing you think: {text}", Priority.LOW, ttl_s=THOUGHT_TTL_S)
        else:
            self._tell(f"[body] {text}", Priority.LOW, reply=False)

    def _ended(self, reason: str) -> None:
        self.log.state = "idle"
        self.log.error = reason
        self.log.progress = ""
        self._idle_since = self._clock()
        self._show()

    def _tell(
        self, text: str, priority: Priority, *, reply: bool = True, ttl_s: float | None = None
    ) -> None:
        if self.reports.full():
            self.reports.get_nowait()
        self.reports.put_nowait(Report(text, priority, reply, ttl_s, self.log.game))

    def _show(self) -> None:
        """The plugin's card in the app: what she is doing now."""
        log = self.log
        game = log.game
        if log.state == "starting":
            if log.progress:
                self._ctx.set_status(
                    {
                        "en": f"Starting {game}: {log.progress}",
                        "uk": f"Запускаю {game}: {log.progress}",
                        "ru": f"Запускаю {game}: {log.progress}",
                    }
                )
            else:
                self._ctx.set_status(
                    {
                        "en": f"Starting {game}: getting ready",
                        "uk": f"Запускаю {game}: готуюся",
                        "ru": f"Запускаю {game}: готовлюсь",
                    }
                )
        elif log.state == "playing":
            last = log.thoughts[-1]["text"] if log.thoughts else ""
            tail = f": {last}" if last else ""
            self._ctx.set_status(
                {
                    "en": f"Playing {game}{tail}",
                    "uk": f"Граю в {game}{tail}",
                    "ru": f"Играю в {game}{tail}",
                }
            )
        elif log.state == "stopping":
            self._ctx.set_status(
                {"en": f"Stopping {game}", "uk": f"Зупиняю {game}", "ru": f"Останавливаю {game}"}
            )
        elif log.error:
            self._ctx.set_status(log.error, error=True)
        else:
            self._ctx.set_status("")

    # ---- the game pod --------------------------------------------------------------

    def _keep_pod(self) -> None:
        if self._keeper is None or self._keeper.done():
            self._keeper = asyncio.create_task(self._keep())

    async def _keep(self) -> None:
        """Keep the pod's heartbeat fresh while it is wanted; end it once it is not."""
        while True:
            await asyncio.sleep(BEAT_EVERY_S)
            if not self._pod.state.pod_id:
                return
            idle = self._idle_since
            limit = self.config.pod_idle_minutes * 60
            if self.log.state == "idle" and idle is not None and self._clock() - idle >= limit:
                await asyncio.to_thread(self._pod.stop, "she stopped playing")
                return
            await asyncio.to_thread(self._pod.beat)
