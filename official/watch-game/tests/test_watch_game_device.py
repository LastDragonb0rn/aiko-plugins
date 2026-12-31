"""«Watches you play», its part on the gaming PC: OBS, the game's window, the moments.

Without a real OBS or Windows: a small program stands in for OBS, and the
windows are made up. Run with::

    cd <aiko>/server && PYTHONPATH=. uv run pytest <aiko-plugins>/official/watch-game
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import sys
import threading
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PureWindowsPath

import numpy as np
import pytest
from aiko.device import DeviceContext, NoPicture
from PIL import Image

PLUGIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN / "device"))

import watch_game_device as part
from watch_game_device import obs as obs_module
from watch_game_device.moments import Moments, small
from watch_game_device.obs import Obs, ObsError
from watch_game_device.windows import Window, game_name

SCREEN = (0, 0, 1920, 1080)
GAMES = [{"name": "Made-up Quest", "folder": "D:\\Games\\Quest"}]


def window(handle=7, title="Quest", path="D:\\Games\\Quest\\bin\\quest.exe", rect=SCREEN, **kw):
    return Window(handle, title, path, rect, SCREEN, **kw)


def jpeg(level: int = 120, size=(768, 432)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (level, level, level)).save(out, format="JPEG")
    return out.getvalue()


# ---- which window is a game ----------------------------------------------------------


@pytest.mark.parametrize(
    "seen, name",
    [
        (window(rect=(50, 50, 800, 600)), "Made-up Quest"),
        (window(path="D:\\Games\\Quest2\\q.exe", rect=(50, 50, 800, 600)), None),
        (window(title="Other", path="C:\\other\\other.exe"), "Other"),
        (window(title="", path="C:\\other\\other.exe"), "other"),
        (window(title="A film", path="C:\\Program Files\\chrome.exe"), None),
        (window(path="C:\\Windows\\explorer.exe"), None),
        (window(path=""), None),
        (window(minimized=True), None),
        (None, None),
    ],
)
def test_a_game_is_told_by_its_folder_or_by_covering_the_screen(seen, name):
    assert game_name(seen, GAMES) == name


def test_a_game_folder_that_is_a_whole_drive_makes_nothing_a_game():
    small_window = window(path="D:\\notes\\notes.exe", rect=(0, 0, 10, 10))
    assert game_name(small_window, [{"name": "X", "folder": "D:\\"}]) is None


def test_a_game_inside_another_games_folder_has_its_own_name():
    """WG33: Core said one name, the PC part the other."""
    inner = window(path=r"D:\Games\Big\mods\Small\small.exe", rect=(0, 0, 800, 600))
    games = [
        {"name": "Big", "folder": r"D:\Games\Big"},
        {"name": "Small", "folder": r"D:\Games\Big\mods\Small"},
    ]
    assert game_name(inner, games) == game_name(inner, games[::-1]) == "Small"


# ---- the moments ---------------------------------------------------------------------


def play(*parts, seed=1):
    """Kinds of moments in a made-up game: (seconds, how much it moves, level)."""
    rng, moments, at, found = np.random.default_rng(seed), Moments(), 0.0, []
    for seconds, noise, level in parts:
        for _ in range(int(seconds * 3)):
            picture = level + rng.normal(0, max(noise, 0.01), (54, 96))
            moment = moments.see(picture.clip(0, 255).astype(np.int16), at)
            if moment:
                found.append((moment.kind, round(moment.at)))
            at += 1 / 3
    return found


def test_the_quiet_after_a_storm_is_a_moment():
    assert play((30, 2, 100), (8, 25, 100), (10, 2, 100)) == [("calm", 39)]


def test_a_breath_in_the_middle_of_a_storm_is_none():
    storm = play((30, 2, 100), (5, 25, 100), (0.7, 2, 100), (5, 25, 100), (10, 2, 100))
    assert [at for _, at in storm] == [42]


def test_a_steady_game_has_none_however_much_it_moves():
    assert play((60, 1, 100)) == [] and play((60, 25, 100)) == []


def test_a_short_flash_is_none():
    assert play((30, 2, 100), (0.4, 2, 220), (20, 2, 100)) == []
    assert play((30, 2, 100), (1, 25, 100), (20, 2, 100)) == []


def test_another_screen_that_stays_is_one():
    ((kind, at),) = play((30, 2, 100), (20, 1, 200))
    assert kind == "screen" and 31 <= at <= 33


def test_moments_keep_a_pause_between_them():
    found = play((30, 2, 100), *[(3, 2, 200), (3, 2, 100)] * 6)
    times = [at for _, at in found]
    assert len(found) >= 2 and min(b - a for a, b in zip(times, times[1:], strict=False)) >= 15


def test_a_picture_is_made_small():
    assert small(jpeg(120)).shape == (54, 96)


# ---- fetching OBS --------------------------------------------------------------------


@pytest.fixture
def site(tmp_path):
    """A web server with a zip that stands in for OBS's."""
    root = tmp_path / "site"
    root.mkdir()

    def publish(names=("bin/64bit/obs64.exe",)):
        with zipfile.ZipFile(root / "obs.zip", "w") as archive:
            for name in names:
                archive.writestr(name, b"x" * 1000)
        data = (root / "obs.zip").read_bytes()
        return f"http://127.0.0.1:{server.server_port}/obs.zip", hashlib.sha256(data).hexdigest()

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield publish
    server.shutdown()


def test_obs_is_fetched_checked_and_unpacked(tmp_path, site):
    url, sha = site()
    said = []
    (tmp_path / "obs" / "1.0").mkdir(parents=True)  # an older copy goes
    obs_module.install(tmp_path, lambda what, how: said.append(what), url=url, sha256=sha)
    assert obs_module.installed(tmp_path)
    assert (obs_module.folder(tmp_path) / "bin/64bit/obs64.exe").exists()
    assert [p.name for p in (tmp_path / "obs").iterdir()] == [obs_module.VERSION]
    assert said[0] == "downloading" and said[-1] == "unpacking"


@pytest.mark.parametrize("names, sha", [(["a"], "0" * 64), (["../a"], None)])
def test_a_file_that_is_not_the_checked_one_is_not_unpacked(tmp_path, site, names, sha):
    url, real = site(names)
    with pytest.raises(ObsError) as error:
        obs_module.install(tmp_path, lambda *_: None, url=url, sha256=sha or real)
    assert error.value.code == "changed" and not obs_module.installed(tmp_path)
    assert not list((tmp_path / "obs").glob("*.part")) and not (tmp_path / "a").exists()


def test_no_room_and_no_network_have_their_own_words(tmp_path, monkeypatch):
    with pytest.raises(ObsError) as error:
        obs_module.install(tmp_path, lambda *_: None, url="http://127.0.0.1:9/x", sha256="")
    assert error.value.code == "download"
    monkeypatch.setattr(obs_module, "NEEDS_BYTES", 1 << 60)
    with pytest.raises(ObsError) as error:
        obs_module.install(tmp_path, lambda *_: None)
    assert error.value.code == "disk"


def test_what_goes_into_games_is_not_even_unpacked(tmp_path, monkeypatch):
    """Found on Windows 2026-12-27: OBS put its hook on the PC and a Vulkan layer in
    the registry at its first start, for every game, though nothing asked for it."""
    monkeypatch.setattr(obs_module, "NEEDS_BYTES", 0)
    bad = ["graphics-hook64.dll", "obs-vulkan64.json", "inject-helper32.exe", "get-graphics-offsets64.exe"]
    archive = tmp_path / "obs.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        for name in [*bad, "compatibility.json"]:
            zipped.writestr(f"core/win-capture/data/{name}", "x")
            zipped.writestr(f"data/obs-plugins/win-capture/{name}", "x")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    obs_module.install(tmp_path, lambda *_: None, url=archive.as_uri(), sha256=digest)
    left = {p.name for p in obs_module.folder(tmp_path).rglob("*") if p.is_file()}
    assert left == {".complete", "compatibility.json"}


def test_obs_opens_no_port_and_the_token_is_only_in_its_settings(tmp_path):
    """Found on Windows 2026-12-27: with a port of its own the firewall asks the person."""
    obs_module.configure(tmp_path / "c", port=5000, token="secret")
    written = [p for p in (tmp_path / "c").rglob("*") if p.is_file() and "secret" in p.read_text()]
    assert [p.name for p in written] == ["Aiko.json"]
    door = tmp_path / "c" / "plugin_config" / "obs-websocket" / "config.json"
    assert json.loads(door.read_text())["server_enabled"] is False


# ---- a stand-in for OBS --------------------------------------------------------------

FAKE_OBS = Path(__file__).with_name("fake_obs.py")


def fake_command(root: Path):
    return [sys.executable, str(FAKE_OBS), str(root)], root, root / "config"


def tell(root: Path, **how) -> None:
    (root / "how.json").write_text(json.dumps(how))


def asked(root: Path) -> list[dict]:
    log = root / "asked.jsonl"
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


@pytest.fixture
def root(tmp_path):
    folder = tmp_path / "obs-here"
    folder.mkdir()
    tell(folder, windows=["Quest#3A one:Class:quest.exe"], level=120)
    return folder


async def test_it_starts_answers_and_closes(root):
    obs = Obs(root, command=fake_command)
    await obs.start()
    process = obs._process
    await obs.capture_window("Quest: one", "quest.exe")
    assert Image.open(io.BytesIO(await obs.picture(640))).width == 640
    await obs.capture_screen(1920, 0)
    kinds = [a["inputKind"] for a in asked(root) if a["kind"] == "CreateInput"]
    assert kinds == ["window_capture", "monitor_capture"]
    await obs.close()
    assert process.poll() is not None and not obs.running
    with pytest.raises(ObsError):
        await obs.picture(640)


async def test_another_program_on_this_pc_is_not_let_in(root):
    tell(root, windows=[], level=120, stranger=True)
    obs = Obs(root, command=fake_command)
    await obs.start()
    assert await obs.picture(640) is None  # OBS itself answers: no source yet
    await obs.close()


async def test_it_never_uses_the_capture_that_goes_into_the_game(root):
    code = "".join(p.read_text(encoding="utf-8") for p in (PLUGIN / "device").rglob("*.py"))
    assert "game_capture" not in code and "StartStream" not in code and "StartRecord" not in code


async def test_a_window_obs_does_not_have_is_said(root):
    obs = Obs(root, command=fake_command)
    await obs.start()
    with pytest.raises(ObsError) as error:
        await obs.capture_window("Other", "other.exe")
    assert error.value.code == "no_window"
    await obs.close()


async def test_an_obs_that_closes_at_once_is_a_start_problem(root):
    tell(root, die=True)
    with pytest.raises(ObsError) as error:
        await Obs(root, command=fake_command).start()
    assert error.value.code == "start"


# ---- the whole part ------------------------------------------------------------------


class Desktop:
    supported = True

    def __init__(self):
        self.open: dict[int, Window] = {}
        self.at = 0
        # The program of every window has been running for so long.
        self.age: float | None = 1000.0

    def running_s(self, _handle):
        return self.age

    def show(self, *windows: Window) -> None:
        self.open |= {w.handle: w for w in windows}
        self.at = windows[-1].handle

    def front(self):
        return self.open.get(self.at)

    def window(self, handle):
        return self.open.get(handle)


class Bench:
    def __init__(self, tmp_path, root):
        self.sent: list[dict] = []
        self.shown: list[bool] = []
        self.root = root

        async def send(message):
            self.sent.append(message.get("data", message))

        async def show(_source, on):
            self.shown.append(on)

        self.ctx = DeviceContext(
            "watch-game",
            "1.0.0",
            tmp_path / "data",
            send,
            permissions={"screen": ["source"]},
            _show_source=show,
        )
        self.desktop = Desktop()
        self.watch = part.Watch(
            self.ctx, desktop=self.desktop, make_obs=lambda: Obs(root, command=fake_command)
        )

    def steps(self) -> list[str]:
        return [m["step"] for m in self.sent if m.get("event") == "state"]

    async def until(self, check, seconds=8.0):
        async with asyncio.timeout(seconds):
            while not check():
                await asyncio.sleep(0.02)

    async def step(self, name):
        await self.until(lambda: self.watch.step == name)


@pytest.fixture
async def bench(tmp_path, root, monkeypatch):
    monkeypatch.setattr(part, "FIND_S", 0.02)
    monkeypatch.setattr(part, "ANEW_S", 0.1)
    monkeypatch.setattr(part, "IN_FRONT_S", 0.0)
    monkeypatch.setattr(part, "EVERY_S", 0.03)
    done = obs_module.folder(tmp_path / "data")
    done.mkdir(parents=True)
    (done / ".complete").write_text("")
    bench = Bench(tmp_path, root)
    yield bench
    await bench.watch.leave()


async def test_it_waits_for_a_game_and_lets_her_see_it(bench):
    await bench.watch.handle({"do": "watch", "games": GAMES})
    await bench.step("waiting")
    # WG29: until there is a picture she sees what she was shown before.
    assert bench.shown == [] and bench.watch.obs is None
    with pytest.raises(NoPicture, match="waits for a game"):
        await asyncio.to_thread(bench.watch.read, 640)
    bench.desktop.show(window(title="Quest: one"))
    await bench.step("watching")
    assert bench.watch.state()["game"] == "Made-up Quest"
    assert Image.open(io.BytesIO(await asyncio.to_thread(bench.watch.read, 1920))).width == 1920
    await bench.watch.handle({"do": "peek"})
    assert base64.b64decode(bench.sent[-1]["picture"])[:2] == b"\xff\xd8"
    obs = bench.watch.obs
    await bench.watch.handle({"do": "stop"})
    assert bench.shown == [True, False] and not obs.running
    assert bench.steps() == ["waiting", "starting", "watching", "off"]


async def test_obs_never_runs_while_a_game_starts(bench, monkeypatch):
    """WG21: 2026-12-29 a game begun with OBS open stayed at 30 frames a second."""
    monkeypatch.setattr(part, "UNDER_WAY_S", 50.0)
    bench.desktop.age = 3.0
    bench.desktop.show(window(title="Quest: one"))
    await bench.watch.handle({"do": "watch", "games": GAMES})
    await bench.until(lambda: bench.watch.state()["game"] == "Made-up Quest")
    await asyncio.sleep(0.1)
    assert bench.watch.step == "waiting" and bench.watch.obs is None
    with pytest.raises(NoPicture, match="only just started"):
        await bench.watch.picture(640)
    bench.desktop.age = 51.0
    await bench.step("watching")
    # Closed with the game, so that its next start has no OBS beside it either.
    obs = bench.watch.obs
    bench.desktop.open.clear()
    await bench.step("waiting")
    assert bench.shown == [True, False]
    assert not obs.running and bench.watch.obs is None and bench.watch.state()["game"] == ""
    bench.desktop.age = 1.0
    bench.desktop.show(window(8, title="Quest: one"))
    await bench.until(lambda: bench.watch.state()["game"] == "Made-up Quest")
    bench.desktop.open.clear()  # closed before it was under way
    await bench.until(lambda: bench.watch.state()["game"] == "")
    assert bench.watch.obs is None and bench.steps().count("starting") == 1


@pytest.mark.parametrize("age, stays", [(2609.0, True), (5.0, False)])
async def test_a_window_made_anew_keeps_obs_and_the_match(bench, monkeypatch, age, stays):
    """WG31: the same Apex, a new window: OBS closed, was back in 3 s, half a match was kept."""
    monkeypatch.setattr(part, "ANEW_S", 5.0)
    bench.desktop.show(window(title="Quest: one"))
    await bench.watch.handle({"do": "watch", "games": GAMES})
    await bench.step("watching")
    obs = bench.watch.obs
    bench.desktop.open.clear()
    await asyncio.sleep(0.1)
    bench.desktop.age = age
    bench.desktop.show(window(8, title="Quest: one"))
    if stays:
        await bench.until(lambda: bench.watch.window.handle == 8)
        await asyncio.sleep(0.1)
        assert bench.watch.obs is obs and obs.running and bench.steps()[-1] == "watching"
        assert bench.shown == [True] and bench.steps().count("starting") == 1
    else:  # the game was closed and started again
        await bench.until(lambda: not obs.running)


async def test_obs_does_not_join_the_launcher(bench, monkeypatch):
    """WG32: it had run for 90 s; OBS started, closed with it and was back in 7 s."""
    monkeypatch.setattr(part, "IN_FRONT_S", 0.3)
    bench.desktop.show(window(5, title="Quest launcher"))
    await bench.watch.handle({"do": "watch", "games": GAMES})
    await bench.until(lambda: bench.watch.state()["game"] == "Made-up Quest")
    await asyncio.sleep(0.1)
    del bench.desktop.open[5]
    bench.desktop.show(window(title="Quest: one"))
    await bench.step("watching")
    assert bench.watch.window.handle == 7 and bench.steps().count("starting") == 1


async def test_a_launcher_of_the_same_game_is_no_other_game(bench):
    bench.desktop.show(window(title="Quest: one"))
    await bench.watch.handle({"do": "watch", "games": GAMES})
    await bench.step("watching")
    beside = PureWindowsPath(bench.watch.window.path).with_name("helper.exe")
    bench.desktop.show(window(9, "Helper", str(beside)))
    await asyncio.sleep(0.2)
    assert bench.watch.step == "watching" and bench.steps().count("starting") == 1


async def test_a_game_of_unknown_age_is_waited_for_from_when_it_was_seen(bench, monkeypatch):
    monkeypatch.setattr(part, "UNDER_WAY_S", 0.2)
    bench.desktop.age = None
    bench.desktop.show(window(title="Quest: one"))
    await bench.watch.handle({"do": "watch", "games": GAMES})
    await bench.step("watching")


async def test_asked_again_she_is_shown_obs_again(bench):
    """2026-12-29: another picture had been chosen meanwhile, and «watching» was only said."""
    bench.desktop.show(window(title="Quest: one"))
    await bench.watch.handle({"do": "watch", "games": GAMES})
    await bench.step("watching")
    before = len(bench.shown)
    await bench.watch.handle({"do": "watch", "games": GAMES})
    assert bench.shown[before:] == [True]


async def test_only_the_game_that_was_named_is_watched(bench):
    await bench.watch.handle({"do": "watch", "games": GAMES, "game": "quest"})
    bench.desktop.show(window(9, "Other", "C:\\o\\other.exe"))
    await bench.step("waiting")
    await asyncio.sleep(0.2)
    assert bench.watch.step == "waiting"
    bench.desktop.show(window(title="Quest: one"))
    await bench.step("watching")


@pytest.mark.parametrize(
    "change, why",
    [
        (lambda d: d.open.clear(), "closed"),
        (lambda d: d.show(window(minimized=True)), "minimized"),
    ],
)
async def test_a_game_that_is_not_there_is_no_picture(bench, change, why):
    await bench.watch.handle({"do": "watch", "games": GAMES})
    bench.desktop.show(window(title="Quest: one"))
    await bench.step("watching")
    change(bench.desktop)
    with pytest.raises(NoPicture, match=why):
        await bench.watch.picture(640)


async def test_a_black_window_is_taken_as_its_screen_only_while_it_is_in_front(bench, monkeypatch):
    monkeypatch.setattr(part, "BLACK_S", 0.1)
    tell(bench.root, windows=["Quest:C:quest.exe"], level={"window_capture": 0, "monitor_capture": 90})
    await bench.watch.handle({"do": "watch", "games": GAMES})
    bench.desktop.show(window())
    await bench.until(lambda: bench.watch._by_screen)
    assert await bench.watch.picture(640)
    # A chat over the game: what the screen shows now is not the game.
    bench.desktop.show(window(9, "Chat", "C:\\chat.exe", (0, 0, 500, 500)))
    with pytest.raises(NoPicture, match="another window"):
        await bench.watch.picture(640)


async def test_a_window_obs_does_not_list_is_taken_as_its_screen(bench, monkeypatch):
    """WG13: such a game was waited for without end, and nobody was told."""
    monkeypatch.setattr(part, "UNLISTED_S", 0.2)
    tell(bench.root, windows=["Chat:C:chat.exe"], level=90)
    await bench.watch.handle({"do": "watch", "games": GAMES})
    bench.desktop.show(window())
    await bench.step("watching")
    assert bench.watch._by_screen and await bench.watch.picture(640)


async def test_a_black_picture_is_never_passed_for_the_game(bench):
    tell(bench.root, windows=["Quest:C:quest.exe"], level=0)
    await bench.watch.handle({"do": "watch", "games": GAMES})
    bench.desktop.show(window())
    await bench.step("watching")
    with pytest.raises(NoPicture, match="black"):
        await bench.watch.picture(640)


async def test_a_moment_goes_with_the_seconds_before_it(bench, monkeypatch):
    class Now:
        count = 0

        def see(self, _picture, at):
            Now.count += 1
            return part.moments.Moment("calm", at) if Now.count == 40 else None

    monkeypatch.setattr(part, "Moments", Now)
    monkeypatch.setattr(part, "AGES_S", (0.9, 0.5, 0.2))
    await bench.watch.handle({"do": "watch", "games": GAMES})
    bench.desktop.show(window(title="Quest: one"))
    await bench.until(lambda: any(m.get("event") == "moment" for m in bench.sent))
    (moment,) = [m for m in bench.sent if m.get("event") == "moment"]
    ages = [p["age"] for p in moment["pictures"]]
    assert len(ages) == 4 and ages == sorted(ages, reverse=True) and ages[-1] == 0
    widths = [
        Image.open(io.BytesIO(base64.b64decode(p["jpeg"]))).width for p in moment["pictures"]
    ]
    assert widths == [768, 768, 768, 1920] and moment["kind"] == "calm"


async def test_obs_closed_by_somebody_is_started_again_then_given_up(bench):
    bench.desktop.show(window(title="Quest: one"))
    await bench.watch.handle({"do": "watch", "games": GAMES})
    for _ in range(part.RESTARTS + 1):
        await bench.until(lambda: bench.watch.obs is not None and bench.watch.step == "watching")
        dead = bench.watch.obs
        dead._process.kill()
        await bench.until(lambda dead=dead: bench.watch.obs is not dead)
    await bench.step("problem")
    assert bench.watch.problem == "lost" and bench.shown[-1] is False


async def test_a_stop_in_the_middle_of_closing_leaves_no_obs_behind(bench, monkeypatch):
    """An OBS that ignores the polite ask is ended, also when the first close was cut short."""
    monkeypatch.setattr(obs_module, "_ask_to_close", lambda _process: None)
    monkeypatch.setattr(obs_module, "CLOSE_S", 0.3)
    await bench.watch.handle({"do": "watch", "games": GAMES})
    bench.desktop.show(window(title="Quest: one"))
    await bench.step("watching")
    process = bench.watch.obs._process
    closing = asyncio.create_task(bench.watch._close())
    await asyncio.sleep(0.05)
    closing.cancel()
    await asyncio.gather(closing, return_exceptions=True)
    await bench.watch.handle({"do": "stop"})
    assert process.poll() is not None and bench.watch.obs is None and bench.watch.step == "off"


async def test_without_obs_it_asks_and_never_downloads_by_itself(bench, monkeypatch):
    (obs_module.folder(bench.ctx.data_dir) / ".complete").unlink()
    fetched = []

    def install(data, say):
        fetched.append(data)
        say("downloading", 0.5)
        (obs_module.folder(data) / ".complete").write_text("")

    monkeypatch.setattr(obs_module, "install", install)
    await bench.watch.handle({"do": "watch", "games": GAMES})
    assert bench.steps() == ["missing"] and not fetched
    await bench.watch.handle({"do": "install"})
    await bench.watch.handle({"do": "watch", "games": GAMES})  # "let's play" meanwhile
    await bench.step("waiting")
    assert len(fetched) == 1 and "installing" in bench.steps()


async def test_a_failed_download_is_said_with_its_reason(bench, monkeypatch):
    def install(data, say):
        raise ObsError("disk")

    (obs_module.folder(bench.ctx.data_dir) / ".complete").unlink()
    monkeypatch.setattr(obs_module, "install", install)
    await bench.watch.handle({"do": "install"})
    await bench.step("problem")
    assert bench.sent[-1]["problem"] == "disk"


async def test_install_leaves_a_copy_that_is_there_alone(bench, monkeypatch):
    """WG16: a second «install» replaced the folder OBS was running from."""
    monkeypatch.setattr(obs_module, "install", lambda *_: pytest.fail("fetched again"))
    await bench.watch.handle({"do": "watch", "games": GAMES})
    await bench.step("waiting")
    await bench.watch.handle({"do": "install"})
    assert bench.watch.step == "waiting" and bench.sent[-1]["step"] == "waiting"
    assert bench.watch._installing is None


async def test_a_blink_of_the_network_does_not_end_the_watching(bench, monkeypatch):
    await bench.watch.handle({"do": "watch", "games": GAMES})
    await bench.step("waiting")
    monkeypatch.setattr(part, "GRACE_S", 0.2)
    bench.watch.lost()
    await bench.watch.handle({"do": "state"})
    await asyncio.sleep(0.4)
    assert bench.watch.step == "waiting"
    bench.watch.lost()
    await bench.step("off")
    assert bench.shown[-1] is False


def test_the_copy_of_obs_is_pinned():
    """An empty or cut digest would make every install fail as «changed»."""
    assert len(bytes.fromhex(obs_module.SHA256)) == 32 and obs_module.VERSION in obs_module.URL
