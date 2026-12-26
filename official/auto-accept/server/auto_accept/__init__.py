"""Auto-accept: she presses Accept when a match is found, while you are away.

Asked («прими матч за меня», or the button on the plugin's card), she
watches the screen of the PC you play on for a while: every second and a
half a small picture through `ctx.screen.look`. When the same green Accept
button shows on two pictures in a row she clicks its middle with
`ctx.screen.click` (SDK 1.13), which is Core's hands: logged, on her badge,
and refused while her hands are stopped. Then she tells you: out loud in a
conversation, or (SDK 1.14) in a private message when nobody is in a call,
since the watcher runs with no conversation too (`always`). She keeps
watching until the time is up or you say stop, since a match someone
declined brings the queue back.
"""

from __future__ import annotations

import asyncio
import time

from pydantic import Field

from aiko.sdk import PluginConfig, PluginContext, Priority, Sensor, is_owner, live

from .finder import Spot, find_accept, same_place

# After a click, the window needs a moment to go away: no second click.
AFTER_CLICK_S = 20.0


class Config(PluginConfig):
    """Settings, filled from `plugins.auto-accept` in the profile."""

    # How often she looks while she watches, in seconds.
    every_s: float = live(Field(1.5, ge=0.5, le=10.0))
    # How long she watches when nobody says how long, in minutes.
    minutes: int = live(Field(30, ge=1, le=180))


class Watcher(Sensor):
    """Looks for the Accept button while armed, and clicks it."""

    name = "watch"
    # SDK 1.14: watch while nobody is in a call too; that is the point.
    always = True

    def __init__(self, ctx: PluginContext, clock=time.monotonic):
        self._ctx = ctx
        self._clock = clock
        self.until = 0.0
        self.accepted = 0
        self._last: Spot | None = None
        self._quiet_until = 0.0
        self._armed = asyncio.Event()

    @property
    def armed(self) -> bool:
        return self.until > self._clock()

    def arm(self, minutes: int | None = None) -> int:
        minutes = max(1, min(180, int(minutes or getattr(self._ctx.config, "minutes", 30))))
        self.until = self._clock() + minutes * 60
        self._last = None
        self._armed.set()
        self._ctx.set_status(
            {
                "en": f"Watching for a match for {minutes} min",
                "uk": f"Чекаю на матч {minutes} хв",
                "ru": f"Жду матч {minutes} мин",
                "es": f"Esperando partida {minutes} min",
                "ja": f"マッチを待機中 {minutes} 分",
            }
        )
        return minutes

    def disarm(self) -> None:
        self.until = 0.0
        self._last = None
        self._armed.clear()
        self._ctx.set_status("")

    async def step(self) -> bool:
        """One look; True when it clicked."""
        screen = self._ctx.screen
        shot = await screen.look(max_width=640, quality=70)
        if shot is None:
            self._ctx.set_status({"en": f"Cannot see the screen: {screen.blind}"}, error=True)
            self._last = None
            return False
        spot = await asyncio.to_thread(find_accept, shot.jpeg)
        seen_twice = spot is not None and self._last is not None and same_place(spot, self._last)
        self._last = spot
        if not seen_twice or self._clock() < self._quiet_until:
            return False
        assert spot is not None
        if not await screen.click(spot.x, spot.y):
            self._ctx.set_status({"en": f"Could not press Accept: {screen.blind}"}, error=True)
            return False
        self.accepted += 1
        self._quiet_until = self._clock() + AFTER_CLICK_S
        self._last = None
        self._ctx.log.info(f"Auto-accept: pressed Accept at {spot.x:.2f},{spot.y:.2f}")
        # At once: telling the owner can take seconds (a chat that refuses first).
        self._ctx.set_status({"en": "Match accepted", "uk": "Матч прийнято", "ru": "Матч принят", "es": "Partida aceptada", "ja": "マッチを承認しました"})
        try:
            await self._ctx.publish(
                "[auto-accept] Нашёлся матч, и ты {сама|сам} нажа{ла|л} «Принять» за хозяина. "
                "Коротко скажи ему, что матч найден и принят, пусть идёт к компьютеру.",
                kind="accepted",
                priority=Priority.HIGH,
                ttl_s=60,
            )
        except RuntimeError:
            # No conversation now: a private message instead (SDK 1.14).
            try:
                await self._ctx.tell_owner("Матч найден и принят, пора к компьютеру.")
            except Exception as e:  # noqa: BLE001 - the status still says it
                self._ctx.log.warning(f"Auto-accept: could not tell the owner ({e})")
        return True

    async def run(self, ctx: PluginContext) -> None:
        while True:
            await self._armed.wait()
            if not self.armed:
                self.disarm()
                continue
            try:
                await self.step()
            except Exception as e:  # noqa: BLE001 - one bad picture must not end the watch
                ctx.log.warning(f"Auto-accept: a look failed ({e})")
            await asyncio.sleep(float(getattr(ctx.config, "every_s", 1.5)))


def register(ctx: PluginContext) -> None:
    watcher = Watcher(ctx)

    async def accept_match_for_me(params, minutes: int = 0):
        """Watch the gaming PC's screen and press Accept when a match is found.

        Use this when your owner asks you to accept the match for them, e.g.
        while they step away from the computer during matchmaking. Works for
        games with a green Accept button (CS2, Dota 2).

        Args:
            minutes: How long to watch; 0 for the usual 30 minutes.
        """
        if not is_owner(params):
            await params.result_callback(
                {"watching": False, "reason": "only your owner may have you click on their PC"}
            )
            return
        armed = watcher.arm(minutes or None)
        await params.result_callback({"watching": True, "minutes": armed})

    async def stop_accepting_matches(params):
        """Stop watching for the match-found window."""
        was = watcher.armed
        watcher.disarm()
        await params.result_callback({"stopped": was, "accepted": watcher.accepted})

    async def start() -> str:
        return f"Watching for {watcher.arm()} min."

    async def stop() -> str:
        watcher.disarm()
        return "Stopped."

    ctx.add_tool(accept_match_for_me)
    ctx.add_tool(stop_accepting_matches)
    ctx.add_sensor(watcher)
    ctx.add_button(
        "start",
        {"en": "Watch for a match", "uk": "Чекати на матч", "ru": "Ждать матч", "es": "Esperar partida", "ja": "マッチを待つ"},
        start,
    )
    ctx.add_button("stop", {"en": "Stop", "uk": "Зупинити", "ru": "Остановить", "es": "Detener", "ja": "停止"}, stop)
