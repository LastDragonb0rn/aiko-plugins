"""The game body store plugin: Lumine 2 playing on the gaming PC.

Tested without the real thing: the device part's runner and installer (a fake
client stands in for Lumine 2's `run.py`, a fake download and installer for
GitHub and `install.ps1`), the server part's controller (a fake device link
stands in for the gaming PC), and the game pod (a fake `ctx.gpu`). Nothing
here starts a pod or presses a key.

Run with::

    cd <aiko>/server && PYTHONPATH=. uv run pytest <aiko-plugins>/official/game-body
"""

from __future__ import annotations

import asyncio
import json
import shlex
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from aiko.device import DeviceContext
from aiko.sdk import PluginContext, Priority

PLUGIN = Path(__file__).resolve().parents[1]
for part in ("server", "device"):
    if str(PLUGIN / part) not in sys.path:
        sys.path.insert(0, str(PLUGIN / part))

import game_body  # noqa: E402
import game_body_device  # noqa: E402
from game_body import pod as pod_module  # noqa: E402
from game_body.controller import GameBody  # noqa: E402
from game_body.pod import GamePod, pod_body, start_script  # noqa: E402
from game_body_device import install as installer  # noqa: E402
from game_body_device import runner as runner_module  # noqa: E402
from game_body_device.runner import LumineRunner  # noqa: E402

# ---- a fake Lumine 2 client ------------------------------------------------------

FAKE_RUN = textwrap.dedent(
    """
    import argparse, json, sys, time
    p = argparse.ArgumentParser()
    p.add_argument("--game"); p.add_argument("--instruction")
    p.add_argument("--start-delay"); p.add_argument("--max-steps")
    p.add_argument("--monitor-index"); p.add_argument("--execution-data-path")
    a = p.parse_args()
    if a.game == "broken_en":
        print("RuntimeError: No visible window for running game process 'Broken.exe'")
        sys.exit(1)
    with open(a.execution_data_path, "w", encoding="utf-8") as f:
        f.write(json.dumps({"step": 1, "thought": ""}) + "\\n")
        f.write(json.dumps({"step": 2, "thought": "The marker is to the right."}) + "\\n")
        f.flush()
        time.sleep(60)
    """
)


def make_client(tmp_path: Path, client: Path | None = None) -> Path:
    """A client folder shaped like Lumine 2's, whose Python is this one."""
    client = client or tmp_path / "client"
    (client / "prompts" / "games").mkdir(parents=True)
    for game in ("cyberpunk_2077_cn", "cyberpunk_2077_en", "genshin_impact_en", "broken_en"):
        (client / "prompts" / "games" / f"{game}.txt").write_text("prompt", encoding="utf-8")
    (client / "run.py").write_text(FAKE_RUN, encoding="utf-8")
    (client / "config.json").write_text(
        json.dumps(
            {
                "default_instruction": "Progress through the main storyline",
                "default_handoff_release_keys": ["W"],
                "games": {"cyberpunk_2077_en": {"process_name": "Cyberpunk2077.exe"}},
            }
        ),
        encoding="utf-8",
    )
    venv = client / ".venv" / "bin"
    venv.mkdir(parents=True)
    (venv / "python").symlink_to(sys.executable)
    return client


def test_runner_lists_games_with_their_settings(tmp_path):
    runner = LumineRunner(make_client(tmp_path))
    assert runner.problem() == ""
    games = {game.key: game for game in runner.games()}
    assert set(games) == {
        "broken_en",
        "cyberpunk_2077_cn",
        "cyberpunk_2077_en",
        "genshin_impact_en",
    }
    assert games["cyberpunk_2077_en"].process == "Cyberpunk2077.exe"
    assert games["genshin_impact_en"].task == "Progress through the main storyline"


def test_runner_prefers_english_prompts_for_a_short_name(tmp_path):
    runner = LumineRunner(make_client(tmp_path))
    assert runner.find("cyberpunk").key == "cyberpunk_2077_en"
    assert runner.find("Cyberpunk 2077 CN").key == "cyberpunk_2077_cn"
    assert runner.find("witcher") is None


def test_runner_says_when_the_client_is_not_installed(tmp_path):
    runner = LumineRunner(tmp_path / "nowhere")
    assert "run.py" in runner.problem()
    (tmp_path / "nowhere").mkdir()
    (tmp_path / "nowhere" / "run.py").write_text("")
    assert runner.problem() == "the Lumine 2 client is not installed yet"
    assert runner.start("cyberpunk", "", "http://x")["event"] == "error"


def test_runner_plays_reports_thoughts_and_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(runner_module, "STOP_GRACE_S", 0.2)
    runner = LumineRunner(make_client(tmp_path))
    report = runner.start("cyberpunk", "Find the car", "http://pod:8000/")
    try:
        assert report == {"event": "started", "game": "cyberpunk_2077_en", "task": "Find the car"}
        assert runner.playing.key == "cyberpunk_2077_en"
        thoughts = []
        for _ in range(100):
            thoughts += [r["text"] for r in runner.poll() if r["event"] == "thought"]
            if thoughts:
                break
            import time

            time.sleep(0.05)
        assert thoughts == ["The marker is to the right."]
    finally:
        stopped = runner.stop()
    assert stopped["event"] == "stopped" and stopped["asked"] is True
    assert runner.playing is None
    assert runner.poll() == []


def test_runner_reports_a_client_that_ends_by_itself(tmp_path):
    runner = LumineRunner(make_client(tmp_path))
    assert runner.start("broken", "", "http://pod")["event"] == "started"
    runner._run.process.wait(10)
    reports = runner.poll()
    assert reports[-1]["event"] == "stopped"
    assert reports[-1]["asked"] is False
    assert "No visible window" in reports[-1]["output"]


def test_runner_passes_the_server_and_task_to_the_client(tmp_path, monkeypatch):
    seen = {}

    class Popen:
        def __init__(self, command, **kwargs):
            seen["command"] = command
            seen["env"] = kwargs["env"]

        def poll(self):
            return None

    monkeypatch.setattr(subprocess, "Popen", Popen)
    monkeypatch.setenv("MODEL_API_URL", "http://stale/v1/chat/completions")
    runner = LumineRunner(make_client(tmp_path), monitor=2)
    runner.start("genshin", "Open the map", "https://pod-8000.proxy.runpod.net/")
    command = seen["command"]
    assert command[command.index("--game") + 1] == "genshin_impact_en"
    assert command[command.index("--instruction") + 1] == "Open the map"
    assert command[command.index("--monitor-index") + 1] == "2"
    assert seen["env"]["MODEL_BASE_URL"] == "https://pod-8000.proxy.runpod.net"
    assert "MODEL_API_URL" not in seen["env"]


# ---- the installer on the gaming PC ------------------------------------------------


def lumine_zip() -> bytes:
    """GitHub's archive of Lumine 2, as far as the installer reads it."""
    import io
    import zipfile

    top = f"Lumine2-{installer.LUMINE_REVISION}"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(f"{top}/README.md", "readme")
        archive.writestr(f"{top}/server/start.sh", "server")
        archive.writestr(f"{top}/client/run.py", "print('client')")
        archive.writestr(f"{top}/client/install.ps1", "# installer")
        archive.writestr(f"{top}/client/prompts/games/cyberpunk_2077_en.txt", "prompt")
    return buffer.getvalue()


def test_install_downloads_unpacks_and_runs_the_clients_installer(tmp_path):
    said: list[tuple[dict[str, str], float | None]] = []
    commands = []

    def fetch(url, progress):
        assert url == installer.ARCHIVE_URL
        progress(0.5)
        progress(1.0)
        return lumine_zip()

    def run(command, cwd, on_line):
        commands.append((command, cwd))
        for line in ("[1/3] Preparing", "[2/3] Installing", "[3/3] Checking"):
            on_line(line)
        return 0

    client = installer.install(
        tmp_path, lambda text, part: said.append((text, part)), fetch=fetch, run=run
    )
    assert client == installer.client_dir(tmp_path)
    assert (client / "run.py").read_text() == "print('client')"
    assert not (client.parent / "server").exists()
    assert commands[0][0][-1] == str(client / "install.ps1") and commands[0][1] == client
    assert set(said[0][0]) == {"en", "uk", "ru", "es", "ja"} and said[0][0]["uk"] != said[0][0]["en"]
    progress = [part for _, part in said if part is not None]
    assert progress == sorted(progress) and progress[-1] == 1.0
    assert installer.installed(tmp_path)
    # Done once: a second call fetches nothing.
    assert installer.install(tmp_path, lambda *a: None, fetch=None, run=run) == client


def test_a_failed_install_says_the_installers_last_line(tmp_path):
    def run(command, cwd, on_line):
        on_line("[2/3] Installing")
        on_line("pip failed: no space left on device")
        return 1

    with pytest.raises(RuntimeError, match="no space left on device"):
        installer.install(tmp_path, lambda *a: None, fetch=lambda u, p: lumine_zip(), run=run)
    assert not installer.installed(tmp_path)


def test_the_client_and_the_pod_are_the_same_revision():
    assert installer.LUMINE_REVISION == pod_module.LUMINE_REVISION


# ---- the device part ------------------------------------------------------------------


async def settle():
    for _ in range(10):
        await asyncio.sleep(0)


def device_ctx(tmp_path: Path) -> tuple[DeviceContext, list[dict]]:
    sent: list[dict] = []

    async def send(message):
        sent.append(message)

    ctx = DeviceContext("game-body", "1.0.0", tmp_path / "data", send)
    ctx.data_dir.mkdir(parents=True)
    return ctx, sent


def installed_client(tmp_path: Path, ctx: DeviceContext) -> Path:
    client = installer.client_dir(ctx.data_dir)
    make_client(tmp_path, client)
    (client.parent / ".installed").write_text("x")
    return client


async def test_the_device_part_says_it_is_not_installed_yet(tmp_path):
    ctx, sent = device_ctx(tmp_path)
    game_body_device.register(ctx)
    await settle()
    state = sent[0]["data"]
    assert state["event"] == "state" and state["installed"] is False
    assert state["games"] == []
    # The plugin's card says what is missing, in the app's language.
    status = next(m for m in sent if m["type"] == "plugin-status")
    assert "not installed" in status["text"] and set(status["texts"]) == {"en", "uk", "ru", "es", "ja"}


async def test_the_device_part_plays_and_shows_the_game_window(tmp_path, monkeypatch):
    monkeypatch.setattr(runner_module, "STOP_GRACE_S", 0.2)
    ctx, sent = device_ctx(tmp_path)
    installed_client(tmp_path, ctx)
    game_body_device.register(ctx)
    await settle()
    assert sent[0]["data"]["installed"] is True
    handler = ctx.handlers[0]
    await handler({"do": "play", "game": "cyberpunk", "task": "Drive", "server": "http://x"})
    started = [m["data"] for m in sent if m["data"].get("event") == "started"]
    assert started == [{"event": "started", "game": "cyberpunk_2077_en", "task": "Drive"}]
    assert ctx.windows == {"cyberpunk2077.exe"}
    for _ in range(100):
        if any(m["data"].get("event") == "thought" for m in sent):
            break
        await asyncio.sleep(0.05)
    assert any(m["data"].get("text") == "The marker is to the right." for m in sent)
    # The connection drops: nobody could stop her, so she stops herself.
    for callback in ctx.disconnect_handlers:
        await callback()
    assert ctx.windows == set()


# ---- the server part: a fake gaming PC ---------------------------------------------------


class FakeDevice:
    def __init__(self):
        self.connected = True
        self.sent: list[dict] = []
        self.listeners = []
        self.connection_listeners = []

    def on_message(self, listener):
        self.listeners.append(listener)

    def on_connection(self, listener):
        self.connection_listeners.append(listener)

    async def send(self, data):
        from aiko.sdk import DeviceUnavailable

        if not self.connected:
            raise DeviceUnavailable("gone")
        self.sent.append(data)

    def tell(self, message):
        for listener in self.listeners:
            listener(message)


class FakePod:
    def __init__(self, *, fail=""):
        self.url = ""
        self.available = True
        self.fail = fail
        self.stopped = []
        self.state = type("State", (), {"pod_id": ""})()

    def ensure(self, config, say):
        say("Game pod p1 on RTX 5090; waiting for Lumine 2 to come up.")
        if self.fail:
            raise RuntimeError(self.fail)
        self.url = "https://p1-8000.proxy.runpod.net"
        return self.url

    def stop(self, because):
        self.stopped.append(because)


class Services:
    def __init__(self, device):
        self._device = device

    def device(self, plugin_id):
        return self._device


GAMES = [
    {"key": "cyberpunk_2077_en", "process": "Cyberpunk2077.exe", "task": "Main story"},
    {"key": "genshin_impact_en", "process": "GenshinImpact.exe", "task": "Explore"},
]


def make_body(*, server_url="http://lumine:8000", pod=None, installed=True):
    device = FakeDevice()
    ctx = PluginContext(
        plugin_id="game-body",
        config=game_body.Config(server_url=server_url),
        _services=Services(device),
    )
    body = GameBody(ctx, pod or FakePod())
    if installed:
        device.tell({"event": "state", "installed": True, "games": GAMES, "playing": None})
    return body, device, ctx


def reports(body: GameBody) -> list:
    found = []
    while not body.reports.empty():
        found.append(body.reports.get_nowait())
    return found


async def test_play_sends_the_game_task_and_server_to_the_gaming_pc():
    body, device, ctx = make_body()
    answer = await body.play("cyberpunk", "Find the car")
    assert answer["playing"] == "starting" and answer["game"] == "cyberpunk_2077_en"
    await settle()
    assert device.sent == [
        {
            "do": "play",
            "game": "cyberpunk_2077_en",
            "task": "Find the car",
            "server": "http://lumine:8000",
            "monitor": 1,
        }
    ]
    assert ctx.status.text.startswith("Starting cyberpunk_2077_en")


async def test_reports_reach_the_conversation_and_the_card():
    body, device, ctx = make_body()
    await body.play("cyberpunk", "")
    await settle()
    device.tell({"event": "started", "game": "cyberpunk_2077_en", "task": "Main story"})
    device.tell({"event": "thought", "text": "The car is behind me."})
    device.tell({"event": "thought", "text": "Turning left."})
    told = reports(body)
    assert "You are now playing cyberpunk_2077_en" in told[0].text
    assert told[1].text == "[body] While playing you think: The car is behind me."
    assert told[1].priority is Priority.LOW and told[1].reply is True
    # A second thought soon after goes in quietly.
    assert told[2].text == "[body] Turning left." and told[2].reply is False
    assert ctx.status.text == "Playing cyberpunk_2077_en: Turning left."
    # The card speaks the app's language; the game and her thought stay as they are.
    ru = ctx.status.texts["ru"]
    assert ru != ctx.status.text and ru.endswith("cyberpunk_2077_en: Turning left.")
    device.tell({"event": "stopped", "asked": False, "output": "No visible window"})
    assert "ended by itself: No visible window" in reports(body)[0].text
    assert ctx.status.error is True


async def test_stop_asks_the_pc_and_a_lost_pc_ends_the_game():
    body, device, ctx = make_body()
    await body.play("genshin", "")
    await settle()
    device.tell({"event": "started", "game": "genshin_impact_en"})
    await body.stop("asked")
    assert device.sent[-1] == {"do": "stop"}
    device.tell({"event": "stopped", "asked": True})
    assert body.log.state == "idle"
    await body.play("genshin", "")
    await settle()
    for listener in device.connection_listeners:
        listener(False)
    assert body.log.state == "idle"
    assert "gaming PC disconnected" in reports(body)[-1].text


async def test_why_she_cannot_play():
    body, device, _ = make_body(installed=False)
    assert "not installed" in body.unavailable()
    device.tell({"event": "state", "installed": False, "installing": True})
    assert "being installed" in body.unavailable()
    device.tell({"event": "state", "installed": True, "games": []})
    assert "no game prompts" in body.unavailable()
    device.connected = False
    assert "not connected" in body.unavailable()
    assert (await body.play("cyberpunk", ""))["playing"] is False


async def test_unknown_game_lists_the_known_ones():
    body, _, _ = make_body()
    answer = await body.play("witcher", "")
    assert answer["known_games"] == ["cyberpunk_2077_en", "genshin_impact_en"]


async def test_without_a_server_the_game_pod_is_started_first():
    pod = FakePod()
    body, device, _ = make_body(server_url="", pod=pod)
    answer = await body.play("cyberpunk", "")
    assert "game pod is starting" in answer["note"]
    for _ in range(50):
        await asyncio.sleep(0.01)
        if device.sent:
            break
    assert device.sent[0]["server"] == "https://p1-8000.proxy.runpod.net"
    await body.unload()


async def test_a_pod_that_fails_tells_her_why():
    body, device, ctx = make_body(server_url="", pod=FakePod(fail="install.sh failed"))
    await body.play("cyberpunk", "")
    for _ in range(50):
        await asyncio.sleep(0.01)
        if body.log.state == "idle":
            break
    assert body.log.error == "install.sh failed"
    assert "Could not start playing cyberpunk_2077_en: install.sh failed" in reports(body)[-1].text
    assert device.sent == []
    await body.unload()


async def test_install_is_asked_of_the_pc_once():
    body, device, _ = make_body(installed=False)
    assert "Installing" in await body.install()
    assert device.sent == [{"do": "install"}]
    device.tell({"event": "state", "installed": True, "games": GAMES})
    assert "already installed" in await body.install()


async def test_the_pc_coming_back_is_asked_for_its_state():
    body, device, _ = make_body(installed=False)
    for listener in device.connection_listeners:
        result = listener(True)
        if result is not None:
            await result
    assert device.sent == [{"do": "state"}]


# ---- the plugin as Core loads it -------------------------------------------------------


def test_the_plugin_registers_tools_a_sensor_and_buttons(tmp_path, monkeypatch):
    monkeypatch.setenv("AIKO_HOME", str(tmp_path))

    class Gpu:
        available = True

    class AllServices(Services):
        def gpu(self, plugin_id):
            return Gpu()

    ctx = PluginContext(
        plugin_id="game-body",
        config=game_body.Config(),
        permissions={"gpu": ["runpod"]},
        _services=AllServices(FakeDevice()),
    )
    game_body.register(ctx)
    assert [tool.__name__ for tool in ctx.tools] == ["play_game", "stop_playing"]
    assert set(ctx.buttons) == {"install", "stop", "end_pod"}
    for button in ctx.buttons.values():
        assert set(button.label) == {"en", "uk", "ru", "es", "ja"}
    assert len(ctx.sensors) == 1 and len(ctx.unload_listeners) == 1


async def test_only_the_owner_can_make_her_play(tmp_path, monkeypatch):
    monkeypatch.setenv("AIKO_HOME", str(tmp_path))

    class AllServices(Services):
        def gpu(self, plugin_id):
            return type("Gpu", (), {"available": True})()

    ctx = PluginContext(
        plugin_id="game-body",
        config=game_body.Config(),
        permissions={"gpu": ["runpod"]},
        _services=AllServices(FakeDevice()),
    )
    game_body.register(ctx)
    results = []

    class Params:
        app_resources = None

        async def result_callback(self, result):
            results.append(result)

    await ctx.tools[0](Params(), "cyberpunk")
    assert results == [
        {"playing": False, "reason": "only your owner may have you play on their PC"}
    ]


# ---- the game pod ------------------------------------------------------------------


DEFAULTS = {
    "cloud": "SECURE",
    "mounts": {"global": [{"volumeId": "vol1", "path": "/workspace"}]},
    "volume": "/workspace",
    "folder": "/workspace/aisuka/plugins/game-body",
    "max_hours": 4,
    "heartbeat": "/tmp/aiko.alive",
    "watchdog": "print('watchdog')\n",
}


class FakeGpu:
    def __init__(self, *, busy=(), log=""):
        self.busy = set(busy)
        self.created: list[dict] = []
        self.terminated: list[str] = []
        self.log = log
        self.pods: dict[str, dict] = {}
        self.available = True
        self.defaults = DEFAULTS

    def create(self, body):
        if body["gpu"]["id"] in self.busy:
            raise RuntimeError("no instances available")
        pod_id = f"pod{len(self.created) + 1}"
        self.created.append(body)
        self.pods[pod_id] = {"id": pod_id, "desiredStatus": "RUNNING"}
        return self.pods[pod_id]

    def get(self, pod_id):
        return self.pods.get(pod_id, {})

    def terminate(self, pod_id):
        self.terminated.append(pod_id)
        self.pods.pop(pod_id, None)

    def exec(self, pod_id, script, timeout=20):
        return {"stdout": self.log}

    @staticmethod
    def proxy_url(pod_id, port):
        return f"https://{pod_id}-{port}.proxy.runpod.net"


def test_pod_body_uses_the_volume_and_a_blackwell_card():
    body = pod_body(game_body.Config(pod_idle_minutes=10), DEFAULTS, "NVIDIA GeForce RTX 5090")
    assert body["image"] == pod_module.IMAGE
    assert body["gpu"]["id"] == "NVIDIA GeForce RTX 5090"
    assert body["ports"] == ["8000/http"]
    assert body["mounts"] == DEFAULTS["mounts"]
    assert body["env"]["AIKO_GRACE"] == str(10 * 60 + 600)
    assert body["env"]["AIKO_LIMIT"] == str(4 * 3600 + 900)


def test_start_script_is_valid_bash_and_keeps_its_work_on_the_volume(tmp_path):
    inner = shlex.split(start_script("LumineResearch/Lumine2-EN", DEFAULTS))[2]
    script = tmp_path / "start.sh"
    script.write_text(inner)
    subprocess.run(["bash", "-n", str(script)], check=True)
    folder = DEFAULTS["folder"]
    assert f"{folder}/models/LumineResearch--Lumine2-EN" in inner
    assert f"checkout -q {pod_module.LUMINE_REVISION}" in inner
    assert f"ENV_TAR={folder}/env-" in inner
    assert "touch /tmp/aiko.alive" in inner


def test_ensure_tries_gpus_in_order_and_remembers_the_pod(tmp_path):
    gpu = FakeGpu(busy={"NVIDIA GeForce RTX 5090"})
    state = tmp_path / "game-pod.json"
    pod = GamePod(gpu, state, health=lambda url: True, sleep=lambda s: None)
    url = pod.ensure(game_body.Config(), say=lambda line: None)
    assert gpu.created[0]["gpu"]["id"] == "NVIDIA RTX PRO 6000 Blackwell Server Edition"
    assert url == "https://pod1-8000.proxy.runpod.net"
    assert pod_module.load_state(state).pod_id == "pod1"

    again = GamePod(gpu, state, health=lambda url: True, sleep=lambda s: None)
    assert again.ensure(game_body.Config(), say=lambda line: None) == url
    assert len(gpu.created) == 1

    again.stop("done")
    assert gpu.terminated == ["pod1"]
    assert pod_module.load_state(state).pod_id == ""


def test_a_failed_start_ends_the_pod_at_once(tmp_path):
    gpu = FakeGpu(log="body: installing\nbody: FAILED: install.sh failed\n")
    clock = iter(range(0, 10_000, 10))
    pod = GamePod(
        gpu,
        tmp_path / "s.json",
        health=lambda url: False,
        sleep=lambda s: None,
        clock=lambda: next(clock),
    )
    with pytest.raises(RuntimeError, match="install.sh failed"):
        pod.ensure(game_body.Config(), say=lambda line: None)
    assert gpu.terminated == ["pod1"]


def test_no_gpu_at_all(tmp_path):
    gpu = FakeGpu(busy={"NVIDIA GeForce RTX 5090", "NVIDIA RTX PRO 6000 Blackwell Server Edition"})
    pod = GamePod(gpu, tmp_path / "s.json", health=lambda url: True, sleep=lambda s: None)
    with pytest.raises(RuntimeError, match="No GPU"):
        pod.ensure(game_body.Config(), say=lambda line: None)


def test_no_runpod_key(tmp_path):
    gpu = FakeGpu()
    gpu.available = False
    pod = GamePod(gpu, tmp_path / "s.json")
    with pytest.raises(RuntimeError, match="no RunPod key"):
        pod.ensure(game_body.Config(), say=lambda line: None)
