"""Game body (experimental): she plays a game herself, with keyboard and mouse.

Lumine 2 (https://github.com/LumineResearch/Lumine2, Apache 2.0) plays from
the screen the way a person does. This plugin puts its client on the gaming PC
(the device part, run by the desktop app there) and its model on a rented
RunPod GPU, and gives her two tools: `play_game` and `stop_playing`. Only her
owner can start a game: it takes over that PC's keyboard and mouse.
"""

from __future__ import annotations

from pydantic import Field

from aiko.sdk import PluginConfig, PluginContext, Sensor, is_owner, live

from .controller import GameBody, Report
from .pod import GamePod


class Config(PluginConfig):
    """Settings, filled from `plugins.game-body` in the profile."""

    # The Lumine 2 server as the gaming PC reaches it (`http://host:8000`).
    # Empty: a game pod is rented on RunPod when she is asked to play.
    server_url: str = live(Field(""))
    # The weights the game pod serves. Lumine2-EN thinks in English, which is
    # what her own model reads best.
    model: str = Field("LumineResearch/Lumine2-EN")
    # GPU types for the game pod, in order. Lumine's installer supports
    # Blackwell (SM120) out of the box.
    pod_gpus: str = Field("NVIDIA GeForce RTX 5090,NVIDIA RTX PRO 6000 Blackwell Server Edition")
    # The pod is ended this many minutes after she stops playing.
    pod_idle_minutes: int = live(Field(15, ge=1, le=240))
    # A turn of her own about what her body does comes at most this often.
    comment_every_s: float = live(Field(40.0, ge=5.0))
    # The monitor the game is on, numbered from 1.
    monitor: int = live(Field(1, ge=1, le=8))


class BodyReports(Sensor):
    """Tells the conversation what her body does (`GameBody.reports`)."""

    name = "reports"

    def __init__(self, body: GameBody):
        self._body = body

    async def run(self, ctx: PluginContext) -> None:
        while True:
            report: Report = await self._body.reports.get()
            await ctx.publish(
                report.text,
                origin="game",
                kind="body",
                priority=report.priority,
                ttl_s=report.ttl_s,
                requires_reply=report.reply,
                meta={"game": report.game},
            )


def register(ctx: PluginContext) -> None:
    body = GameBody(ctx, GamePod(ctx.gpu, ctx.data_dir / "game-pod.json"))

    async def play_game(params, game: str, task: str = ""):
        """Start playing a game yourself, with your own hands, on the gaming PC.

        Use this only when your owner asks you to play a game yourself, not to
        watch them play. The game must already be open on that PC. While you
        play, notes starting with [body] tell you what your hands are doing
        and thinking; talk about it in your own words.

        Args:
            game: Which game, e.g. "cyberpunk", "genshin".
            task: What to do in the game, in English, short, e.g. "Progress
                through the main storyline" or "Find the car". Empty keeps the
                game's usual task.
        """
        if not is_owner(params):
            await params.result_callback(
                {"playing": False, "reason": "only your owner may have you play on their PC"}
            )
            return
        result = await body.play(game, task)
        ctx.log.info(f"Game body: play_game({game!r}, {task!r}) -> {result}")
        await params.result_callback(result)

    async def stop_playing(params):
        """Stop playing the game you are playing yourself, and let go of the PC.

        Use this when anyone asks you to stop playing, or when you are done.
        """
        await params.result_callback(await body.stop("asked in conversation"))

    async def install() -> str:
        return await body.install()

    async def stop() -> str:
        result = await body.stop("stopped from the app")
        return "Stopped." if result.get("game") else "She was not playing."

    async def end_pod() -> str:
        await body.end_pod("ended from the app")
        return "The game pod is ended."

    ctx.add_tool(play_game)
    ctx.add_tool(stop_playing)
    ctx.add_sensor(BodyReports(body))
    ctx.add_button(
        "install",
        {
            "en": "Install the game client",
            "uk": "Встановити ігровий клієнт",
            "ru": "Установить игровой клиент",
        },
        install,
    )
    ctx.add_button(
        "stop",
        {"en": "Stop playing", "uk": "Зупинити гру", "ru": "Остановить игру"},
        stop,
    )
    ctx.add_button(
        "end_pod",
        {
            "en": "End the game server",
            "uk": "Вимкнути ігровий сервер",
            "ru": "Выключить игровой сервер",
        },
        end_pod,
    )
    ctx.on_unload(body.unload)
