"""The Auto-accept plugin: finds the green Accept button and presses it (roadmap 6.2.4, case C39)."""

import asyncio
import importlib
import sys
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw

from aiko.sdk import PluginContext, Shot

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
auto_accept = importlib.import_module("auto_accept")
finder = importlib.import_module("auto_accept.finder")

GREEN = (76, 175, 80)


def jpeg(draw=None, size=(1280, 720), ground=(24, 26, 32)) -> bytes:
    image = Image.new("RGB", size, ground)
    if draw:
        draw(ImageDraw.Draw(image), size)
    out = BytesIO()
    image.save(out, "JPEG", quality=70)
    return out.getvalue()


def accept_button(d, size):
    w, h = size
    # A CS2-like match-found window: a dark panel and a wide green button.
    d.rectangle([w * 0.3, h * 0.3, w * 0.7, h * 0.7], fill=(40, 44, 52))
    d.rectangle([w * 0.38, h * 0.55, w * 0.62, h * 0.63], fill=GREEN)
    d.text((w * 0.47, h * 0.58), "ACCEPT", fill=(255, 255, 255))


def test_the_button_is_found_in_the_middle():
    spot = finder.find_accept(jpeg(accept_button))
    assert spot is not None
    assert abs(spot.x - 0.5) < 0.03 and abs(spot.y - 0.59) < 0.03


def test_other_green_things_are_not_the_button():
    # Grass over the whole screen, a small icon in a corner, a thin green line, a tall bar.
    assert finder.find_accept(jpeg(ground=(60, 160, 50))) is None
    assert finder.find_accept(jpeg(lambda d, s: d.rectangle([20, 20, 60, 50], fill=GREEN))) is None
    assert (
        finder.find_accept(jpeg(lambda d, s: d.rectangle([100, 360, 1180, 364], fill=GREEN)))
        is None
    )
    assert (
        finder.find_accept(jpeg(lambda d, s: d.rectangle([620, 100, 680, 600], fill=GREEN))) is None
    )
    # A green button at the very edge of the screen is not a match window.
    assert (
        finder.find_accept(jpeg(lambda d, s: d.rectangle([20, 600, 260, 660], fill=GREEN))) is None
    )


class FakeScreen:
    def __init__(self, pictures):
        self.pictures = list(pictures)
        self.clicks = []
        self.blind = ""
        self.refuse = ""
        self.playing = None
        self.games = []

    async def look(self, **kwargs):
        if not self.pictures:
            self.blind = "no PC"
            return None
        return Shot(self.pictures.pop(0), 1280, 720)

    async def click(self, x, y):
        if self.refuse:
            self.blind = self.refuse
            return False
        self.clicks.append((round(x, 2), round(y, 2)))
        return True


def setup(monkeypatch, pictures):
    ctx = PluginContext(plugin_id="auto-accept", config=auto_accept.Config())
    screen = FakeScreen(pictures)
    published = []

    async def publish(event):
        published.append(event)

    ctx._publisher = publish
    monkeypatch.setattr(PluginContext, "screen", property(lambda self: screen))
    auto_accept.register(ctx)
    watcher = next(s for s in ctx.sensors if isinstance(s, auto_accept.Watcher))
    return ctx, watcher, screen, published


def test_it_clicks_once_the_button_shows_twice_and_tells_her(monkeypatch):
    nothing, button = jpeg(), jpeg(accept_button)
    ctx, watcher, screen, published = setup(monkeypatch, [nothing, button, button, button, button])
    watcher.arm(5)
    assert watcher.armed
    results = [asyncio.run(watcher.step()) for _ in range(5)]
    # Seen first on the 2nd picture, pressed on the 3rd; then quiet for a while.
    assert results == [False, False, True, False, False]
    assert screen.clicks == [(0.5, 0.59)]
    assert published and "Принять" in published[0].text
    assert ctx.status.text == "Match accepted"
    # Core resolves the choice for the character (SDK 1.15, case D119).
    from aiko.sdk import gendered

    assert "ты сам нажал" in gendered(published[0].text, "male")
    assert "ты сама нажала" in gendered(published[0].text, "female")


def test_with_no_conversation_it_writes_to_the_owner(monkeypatch):
    button = jpeg(accept_button)
    ctx, watcher, screen, _ = setup(monkeypatch, [button, button])
    told = []

    async def no_conversation(event):
        raise RuntimeError("no conversation running")

    async def tell_owner(self, text):
        told.append((text, self.status.text))
        return True

    ctx._publisher = no_conversation
    monkeypatch.setattr(PluginContext, "tell_owner", tell_owner)
    assert auto_accept.Watcher.always is True
    watcher.arm(5)
    asyncio.run(watcher.step())
    assert asyncio.run(watcher.step()) is True
    # The card says so before the (slow) message goes out.
    assert told == [("Матч найден и принят, пора к компьютеру.", "Match accepted")]
    assert ctx.status.text == "Match accepted"


def test_stopped_hands_mean_no_click(monkeypatch):
    button = jpeg(accept_button)
    ctx, watcher, screen, published = setup(monkeypatch, [button, button])
    screen.refuse = "her hands are stopped"
    watcher.arm(5)
    asyncio.run(watcher.step())
    assert asyncio.run(watcher.step()) is False
    assert screen.clicks == [] and not published
    assert ctx.status.error and "stopped" in ctx.status.text


def _call(tool, **arguments):
    answers = []

    async def result_callback(result):
        answers.append(result)

    asyncio.run(tool(SimpleNamespace(result_callback=result_callback), **arguments))
    return answers[-1]


def test_only_the_owner_turns_it_on_and_anyone_turns_it_off(monkeypatch):
    ctx, watcher, _, _ = setup(monkeypatch, [])
    tools = {t.__name__: t for t in ctx.tools}
    monkeypatch.setattr(auto_accept, "is_owner", lambda params: False)
    assert _call(tools["accept_match_for_me"])["watching"] is False
    monkeypatch.setattr(auto_accept, "is_owner", lambda params: True)
    assert _call(tools["accept_match_for_me"], minutes=10) == {"watching": True, "minutes": 10}
    assert "10" in ctx.status.text
    assert _call(tools["stop_accepting_matches"])["stopped"] is True
    assert not watcher.armed and ctx.status.text == ""
    assert set(ctx.buttons) == {"start", "apex", "stop"}


APEX = {"name": "Apex Legends", "store": "steam", "id": "1", "folder": ""}


def lobby(moved=0, green=False) -> bytes:
    def draw(d, size):
        w, h = size
        d.rectangle([0, 0, w, h * 0.5], fill=(120, 70, 50))
        d.rectangle([0, h * 0.5, w, h], fill=(70, 60, 90))
        # Somebody who breathes, and the queue's clock.
        d.rectangle([w * 0.45 + moved, h * 0.2, w * 0.55 + moved, h * 0.9], fill=(200, 180, 160))
        if green:
            d.rectangle([w * 0.38, h * 0.55, w * 0.62, h * 0.63], fill=GREEN)

    return jpeg(draw)


LOADING = jpeg(ground=(10, 12, 16))


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def apex(monkeypatch, pictures, listed=True):
    """A watch with Apex in front, and `look()`: one step, 1.5 s after the last."""
    ctx, watcher, screen, published = setup(monkeypatch, pictures)
    clock = watcher._clock = Clock()
    if listed:
        screen.playing, screen.games = APEX, [APEX]

    def look():
        clock.now += 1.5
        return asyncio.run(watcher.step())

    return ctx, watcher, screen, published, look


def test_in_apex_she_calls_when_the_lobby_is_gone_and_never_clicks(monkeypatch):
    waiting = [lobby(i % 3 * 8, green=True) for i in range(8)]
    ctx, watcher, screen, published, look = apex(monkeypatch, [*waiting, *[LOADING] * 7])
    watcher.arm(5)
    results = [look() for _ in range(15)]
    # Gone for 8 s: seven looks, 1.5 s apart.
    assert results == [False] * 14 + [True]
    assert screen.clicks == []
    assert len(published) == 1 and "Apex" in published[0].text
    assert not watcher.armed and ctx.status.text == "The match is starting"


def test_a_short_flash_or_a_changing_menu_is_no_match(monkeypatch):
    pictures = [LOADING, lobby(), LOADING, *[lobby()] * 5, *[LOADING] * 5, lobby(), *[LOADING] * 5]
    _, watcher, _, published, look = apex(monkeypatch, pictures)
    watcher.arm(5)
    assert not any(look() for _ in pictures)
    assert not published and watcher.armed


def test_a_switch_to_another_window_is_no_match(monkeypatch):
    # The PC says which game is in front every 5 s: until then a browser's
    # picture still counts as Apex.
    browser = jpeg(accept_button, ground=(240, 240, 240))
    pictures = [*[lobby()] * 5, *[browser] * 4, *[browser] * 9, *[browser] * 4]
    _, watcher, screen, published, look = apex(monkeypatch, pictures)
    watcher.arm(5)
    assert not any(look() for _ in range(9))
    screen.playing = None
    assert not any(look() for _ in range(9))
    screen.playing = APEX  # back, and the count starts again
    assert not any(look() for _ in range(4))
    assert screen.clicks == [] and not published


def test_apex_the_pc_does_not_list_is_watched_when_named(monkeypatch):
    green = lobby(green=True)
    ctx, watcher, screen, published, look = apex(
        monkeypatch, [*[green] * 6, *[LOADING] * 7], listed=False
    )
    monkeypatch.setattr(auto_accept, "is_owner", lambda params: True)
    tool = next(t for t in ctx.tools if t.__name__ == "accept_match_for_me")
    assert "press nothing" in _call(tool, game="Apex Legends")["note"]
    assert "Apex" in ctx.status.text
    assert [look() for _ in range(13)] == [False] * 12 + [True]
    assert screen.clicks == [] and len(published) == 1


def test_the_apex_button_never_clicks(monkeypatch):
    ctx, watcher, screen, _, look = apex(monkeypatch, [lobby(green=True)] * 5, listed=False)
    asyncio.run(ctx.buttons["apex"].run())
    assert watcher.only_calls and not any(look() for _ in range(5))
    assert screen.clicks == []


def test_a_click_core_refuses_in_apex_turns_into_a_call(monkeypatch):
    # From the EA app, not named, and an app that does not recognise it.
    green = lobby(green=True)
    ctx, watcher, screen, published, look = apex(
        monkeypatch, [*[green] * 7, *[LOADING] * 7], listed=False
    )
    screen.refuse = "'r5apex_dx12' is off limits"
    watcher.arm(5)
    assert not watcher.only_calls
    results = [look() for _ in range(14)]
    assert results == [False] * 13 + [True]
    assert screen.clicks == [] and len(published) == 1
    assert not ctx.status.error and ctx.status.text == "The match is starting"


def test_apex_recognised_but_not_listed_waits_behind_another_window(monkeypatch):
    browser = jpeg(ground=(240, 240, 240))
    _, watcher, screen, published, look = apex(monkeypatch, [*[lobby()] * 5, *[browser] * 9])
    screen.games = []  # the EA app: known only while it is in front
    watcher.arm(5)
    assert not any(look() for _ in range(5))
    screen.playing = None
    assert not any(look() for _ in range(9)) and not published


def test_a_black_picture_is_said_once_and_is_no_lobby(monkeypatch):
    black = jpeg(ground=(0, 0, 0))
    ctx, watcher, _, published, look = apex(monkeypatch, [*[black] * 8, *[lobby()] * 8])
    watcher.arm(5)
    assert not any(look() for _ in range(8))
    assert ctx.status.error and "borderless" in ctx.status.text
    # The owner switched the game's window: the card watches again.
    assert not any(look() for _ in range(8))
    assert not ctx.status.error and "Watching Apex" in ctx.status.text
    assert len(published) == 1 and "без рамки" in published[0].text
    assert watcher.armed


def test_the_next_watch_in_another_game_clicks_again(monkeypatch):
    button = jpeg(accept_button)
    _, watcher, screen, _ = setup(monkeypatch, [lobby(), button, button])
    screen.playing = APEX
    watcher.arm(5)
    asyncio.run(watcher.step())
    screen.playing = {"name": "Dota 2"}
    watcher.arm(5)
    asyncio.run(watcher.step())
    assert asyncio.run(watcher.step()) is True and len(screen.clicks) == 1


def test_she_knows_there_is_nothing_to_press_in_apex(monkeypatch):
    ctx, _, screen, _ = setup(monkeypatch, [])
    monkeypatch.setattr(auto_accept, "is_owner", lambda params: True)
    screen.playing = APEX
    tool = next(t for t in ctx.tools if t.__name__ == "accept_match_for_me")
    assert "press nothing" in _call(tool)["note"]
