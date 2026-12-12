"""The game body's part on the gaming PC: installs and runs the Lumine 2 client.

What the server part sends (`{"do": ...}`) and what this answers
(`{"event": ...}`):

- `state`: `state` with `installed`, `installing`, `problem`, `games` and
  `playing`, also sent once on start;
- `install`: downloads and installs the client in the background, with the
  progress on the plugin's card; `state` again when done, or `error`;
- `play` (`game`, `task`, `server`, `monitor`): `started` or `error`, then a
  `thought` for each thought the model writes, and `stopped` at the end;
- `stop`: `stopped`.

When the connection to Core drops, a game in progress is stopped: nobody
could stop it, and nobody would hear what it does.
"""

from __future__ import annotations

import asyncio
from typing import Any

from . import install as installer
from .runner import LumineRunner

# How often the client's log is read for thoughts while she plays.
POLL_S = 0.5


class Body:
    def __init__(self, ctx):
        self.ctx = ctx
        self.runner = LumineRunner(installer.client_dir(ctx.data_dir))
        self.installing: asyncio.Task | None = None
        self.watching: asyncio.Task | None = None
        # The game window shown to her while she plays it.
        self.window = ""

    def show(self, executable: str) -> None:
        if self.window:
            self.ctx.show_window(self.window, shown=False)
        self.window = executable
        if executable:
            self.ctx.show_window(executable)

    def state(self) -> dict[str, Any]:
        problem = self.runner.problem()
        playing = self.runner.playing
        return {
            "event": "state",
            "installed": installer.installed(self.ctx.data_dir) and not problem,
            "installing": self.installing is not None and not self.installing.done(),
            "problem": problem,
            "games": [] if problem else [game.as_dict() for game in self.runner.games()],
            "playing": playing.as_dict() if playing else None,
        }

    async def handle(self, message: dict[str, Any]) -> None:
        do = message.get("do")
        if do == "state":
            await self.ctx.send(self.state())
        elif do == "install":
            if self.installing is None or self.installing.done():
                self.installing = asyncio.create_task(self.install())
        elif do == "play":
            await self.play(message)
        elif do == "stop":
            report = await asyncio.to_thread(self.runner.stop)
            self.show("")
            await self.ctx.send(report or {"event": "stopped", "asked": True})

    async def hello(self) -> None:
        """Tell Core where this PC stands, and the card what is missing."""
        state = self.state()
        await self.ctx.send(state)
        if not installer.installed(self.ctx.data_dir):
            await self.ctx.status(NOT_INSTALLED)
        elif state["problem"]:
            await self.ctx.status(state["problem"], error=True)

    async def install(self) -> None:
        loop = asyncio.get_running_loop()

        def say(text: dict[str, str], progress: float | None) -> None:
            asyncio.run_coroutine_threadsafe(self.ctx.status(text, progress=progress), loop)

        try:
            await asyncio.to_thread(installer.install, self.ctx.data_dir, say)
        except Exception as e:  # noqa: BLE001 - told to the person, not raised
            self.ctx.log.warning(f"Game body: install failed ({e})")
            await self.ctx.status(str(e), error=True)
            await self.ctx.send({"event": "error", "error": str(e), "during": "install"})
            return
        await self.ctx.status("")
        await self.ctx.send(self.state())

    async def play(self, message: dict[str, Any]) -> None:
        monitor = message.get("monitor")
        if isinstance(monitor, int) and monitor > 0:
            self.runner.monitor = monitor
        report = await asyncio.to_thread(
            self.runner.start,
            str(message.get("game") or ""),
            str(message.get("task") or ""),
            str(message.get("server") or ""),
        )
        if report.get("event") == "started":
            playing = self.runner.playing
            self.show(playing.process if playing else "")
            if self.watching is None or self.watching.done():
                self.watching = asyncio.create_task(self.watch())
        await self.ctx.send(report)

    async def watch(self) -> None:
        """Send her thoughts, and the end of a run, as the client writes them."""
        while True:
            await asyncio.sleep(POLL_S)
            try:
                reports = await asyncio.to_thread(self.runner.poll)
            except Exception as e:  # noqa: BLE001
                self.ctx.log.warning(f"Game body: could not read the client's log ({e})")
                continue
            for report in reports:
                if report.get("event") == "stopped":
                    self.show("")
                await self.ctx.send(report)
            if self.runner.playing is None and not reports:
                return

    async def stop_everything(self) -> None:
        if self.runner.playing is not None:
            await asyncio.to_thread(self.runner.stop)
        self.show("")
        for task in (self.watching, self.installing):
            if task is not None:
                task.cancel()


NOT_INSTALLED = {
    "en": "The game client is not installed here yet",
    "uk": "Ігровий клієнт тут ще не встановлено",
    "ru": "Игровой клиент здесь ещё не установлен",
}


def register(ctx) -> None:
    body = Body(ctx)
    ctx.on_message(body.handle)
    ctx.on_disconnect(body.stop_everything)
    ctx.on_unload(body.stop_everything)
    asyncio.get_running_loop().create_task(body.hello())
