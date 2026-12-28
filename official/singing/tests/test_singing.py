"""The singing plugin: the list, the page's answers, the installer's checks (cases SG*).

The heavy program is never run here: a small script stands in for it.
"""

import asyncio
import hashlib
import importlib
import json
import os
import re
import sys
import time
import wave
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
singing = importlib.import_module("singing")
lessons_module = importlib.import_module("singing.lessons")
setup = importlib.import_module("singing.studio_setup")
sound = importlib.import_module("singing.sound")

from aiko.sdk.context import PluginDisk  # noqa: E402
from aiko.sdk.songs import SingingVoice  # noqa: E402


def wav(path: Path, seconds: float) -> Path:
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(b"\0\0" * int(8000 * seconds))
    return path


GB = 1024**3


class Shelf:
    def __init__(self, sample: Path | None):
        self.sample, self.songs, self.shown = sample, [], []
        self.answer = {"error": "no songs yet"}
        self.asked = []

    async def sing(self, params, song=""):
        self.asked.append(song)
        return dict(self.answer)

    async def stop(self, params):
        return {"stopped": True}

    def voice(self):
        return SingingVoice("aiko", "Aiko", self.sample, "ru")

    def knows(self, title, artist="", *, voice):
        return (title, artist, voice) in self.songs

    def add(self, path, *, title, artist="", voice):
        assert Path(path).read_bytes() == b"mp3"
        self.songs.append((title, artist, voice))
        return "song"

    def learning(self, songs):
        self.shown = [dict(s) for s in songs]


class Ctx:
    """The parts of PluginContext the plugin uses."""

    def __init__(self, home: Path):
        from loguru import logger

        self.data_dir, self.log = home, logger
        self.songs = Shelf(wav(home / "calm.wav", 3))
        self.jobs, self.apps, self.tools, self.places = {}, {}, [], {}
        self.opened, self.app_here = [], True
        self.started, self.told, self.reachable = [], [], True
        self.next_step, self.status, self.studio = "", {}, home / "studio"
        self.found = [
            PluginDisk("/", 19 * GB, 200 * GB, True),
            PluginDisk("/big", 167 * GB, 900 * GB),
        ]

    def set_next_step(self, app_id):
        self.next_step = app_id

    def set_status(self, text, *, progress=None, error=False):
        self.status = {"text": text, "progress": progress, "error": error} if text else {}

    def disks(self):
        return self.found

    def cache_dir(self, name):
        assert name == "studio"
        return self.studio

    def place_cache(self, name, disk):
        if disk == "/locked":
            raise PermissionError(disk)
        self.studio = self.data_dir / "studio" if disk == "/" else Path(disk) / name
        return self.studio

    def add_job(self, name, run, **_clock):
        self.jobs[name] = run

    def add_app(self, name, title, page, call, places=None, shelf="apps"):
        self.places = places or self.places
        self.apps[name] = (title, page, call, shelf)

    def add_tool(self, tool):
        self.tools.append(tool)

    async def open_app(self, params, app_id, *, place="", words=""):
        assert app_id in self.apps and place in self.places
        self.opened.append((place, words))
        return {"opened": True} if self.app_here else {"error": "no app in this conversation"}

    async def tool(self, name, **args):
        said = []

        class Params:
            async def result_callback(self, result):
                said.append(result)

        await next(t for t in self.tools if t.__name__ == name)(Params(), **args)
        return said[0]

    def on_unload(self, run):
        self.unload = run

    async def start_job(self, name, delay_s=0):
        self.started.append(name)

    async def tell_owner(self, text):
        if self.reachable:
            self.told.append(text)
        return self.reachable

    def received(self, name):
        path = self.data_dir / "received" / name
        if not path.is_file():
            raise FileNotFoundError(name)
        return path


STUDIO = """
import json, pathlib, sys, time
args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
work = pathlib.Path(args["--work"])
assert (work / "source.wav").is_file() and pathlib.Path(args["--prompt"]).is_file()
print(json.dumps({"step": "split", "done": 0.1}), flush=True)
print(json.dumps({"step": "sing", "done": 0.5}), flush=True)
if (work.parent.parent / "wait").exists():
    time.sleep(60)
if (work.parent.parent / "crash").exists():
    print("dll is gone", file=sys.stderr, flush=True)
    raise SystemExit(77)
if (work.parent.parent / "silent").exists():
    print(json.dumps({"error": "no_voice"}), flush=True)
    raise SystemExit(2)
pathlib.Path(args["--out"]).write_bytes(b"mp3")
print(json.dumps({"finished": True, "seconds": 1}), flush=True)
"""


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    (tmp_path / "received").mkdir()
    ctx = Ctx(tmp_path)
    (tmp_path / "studio.py").write_text(STUDIO)
    monkeypatch.setattr(lessons_module, "HERE", tmp_path)
    monkeypatch.setattr(setup, "ready", lambda studio: True)
    monkeypatch.setattr(setup, "python_of", lambda studio: Path(sys.executable))
    singing.register(ctx)
    ctx.page = ctx.apps["songs"][2]
    return ctx


async def learn(ctx, title="Olhos", artist="Iri"):
    wav(ctx.data_dir / "received" / "a.wav", 21)
    return await ctx.page({"op": "learn", "file": "a.wav", "title": title, "artist": artist})


def test_it_sits_on_the_songs_shelf(ctx):
    title, page, _, shelf = ctx.apps["songs"]
    assert shelf == "songs" and set(title) == {"en", "uk", "ru", "es", "ja"}
    assert "aiko.send(" in page


@pytest.mark.asyncio
async def test_a_song_is_learned_and_told_sg3(ctx):
    wav(ctx.data_dir / "received" / "b.wav", 21)
    look = await ctx.page({"op": "look", "file": "b.wav", "name": "01 - Iri - Olhos_Vermelhos.wav"})
    assert look == {"title": "Olhos Vermelhos", "artist": "Iri", "seconds": 21}
    view = await learn(ctx)
    assert [s["state"] for s in view["songs"]] == ["waiting"] and ctx.started == ["learn"]
    assert ctx.songs.shown[0]["title"] == "Olhos"
    assert not (ctx.data_dir / "received" / "a.wav").exists()
    assert await ctx.jobs["learn"]({}) == "1 learned"
    assert ctx.songs.songs == [("Olhos", "Iri", "aiko")] and ctx.songs.shown == []
    assert ctx.told == ["Я выучила «Olhos». Попроси спеть, и я спою."]
    assert not list((ctx.data_dir / "work").iterdir())
    assert (await learn(ctx))["error"] == "known"


@pytest.mark.asyncio
async def test_news_nobody_heard_is_told_later(ctx):
    ctx.reachable = False
    await learn(ctx)
    await ctx.jobs["learn"]({})
    ctx.reachable = True
    await ctx.jobs["again"]({})
    await ctx.jobs["again"]({})
    assert len(ctx.told) == 1


@pytest.mark.asyncio
async def test_a_song_with_no_singing_says_so_and_can_be_tried_again(ctx):
    (ctx.data_dir / "silent").touch()
    await learn(ctx)
    await ctx.jobs["learn"]({})
    view = await ctx.page({})
    assert [(s["state"], s["problem"]) for s in view["songs"]] == [("failed", "no_voice")]
    view = await learn(ctx)
    assert [s["state"] for s in view["songs"]] == ["waiting"]


@pytest.mark.asyncio
async def test_bad_files_are_refused_sg4(ctx):
    received = ctx.data_dir / "received"
    (received / "x.mp3").write_text("not a song")
    wav(received / "short.wav", 5)
    wav(received / "long.wav", 9 * 60)
    (received / "a.txt").write_text("x")
    for name, code in (
        ("x.mp3", "bad_file"),
        ("short.wav", "too_short"),
        ("long.wav", "too_long"),
        ("a.txt", "bad_file"),
        ("gone.mp3", "bad_file"),
    ):
        assert await ctx.page({"op": "look", "file": name, "name": name}) == {"error": code}
        assert not (received / name).exists()
    assert (await learn(ctx, title=" "))["error"] == "no_title"
    ctx.songs.sample = None
    assert (await learn(ctx))["error"] == "no_own_voice"


async def working(ctx):
    (ctx.data_dir / "wait").touch()
    await learn(ctx)
    job = asyncio.create_task(ctx.jobs["learn"]({}))
    async with asyncio.timeout(20):
        while not ctx.songs.shown or ctx.songs.shown[0].get("done") != 0.5:
            await asyncio.sleep(0.02)
    return job


@pytest.mark.asyncio
async def test_the_cross_stops_the_work_sg6(ctx):
    job = await working(ctx)
    await ctx.page({"op": "cancel", "id": ctx.songs.shown[0]["id"]})
    async with asyncio.timeout(10):
        assert await job == "0 learned"
    assert ctx.songs.shown == [] and (await ctx.page({}))["songs"] == []
    assert not list((ctx.data_dir / "work").iterdir())


@pytest.mark.parametrize("how", ["core stops", "plugin off"])
@pytest.mark.asyncio
async def test_a_song_cut_off_goes_on_after_a_restart_sg5(ctx, how):
    job = await working(ctx)
    if how == "core stops":
        job.cancel()
    else:
        await ctx.unload()
    async with asyncio.timeout(10):
        await asyncio.gather(job, return_exceptions=True)
    (ctx.data_dir / "wait").unlink()
    again = lessons_module.Lessons(ctx)
    row = again.waiting()[0]
    assert row["title"] == "Olhos" and "now" not in row
    assert await again.work({}) == "1 learned"


@pytest.mark.asyncio
async def test_a_night_song_waits_for_the_night_sg9(ctx, monkeypatch):
    await ctx.page({"op": "set", "name": "when", "value": "night"})
    await learn(ctx)
    monkeypatch.setattr(lessons_module, "NIGHT", ())
    assert await ctx.jobs["again"]({}) == "0 learned"
    monkeypatch.setattr(lessons_module, "NIGHT", range(24))
    assert await ctx.jobs["again"]({}) == "1 learned"
    assert (await ctx.page({"op": "set", "name": "when", "value": "x"}))["error"] == "failed"
    assert lessons_module.Lessons(ctx).settings["when"] == "night"


@pytest.mark.asyncio
async def test_she_is_told_how_a_song_is_learned_sg8(ctx):
    await learn(ctx)
    said = await ctx.tool("learn_song", title="Coroa")
    assert "Learn a new song" in said["how_to_learn"] and "cannot look" in said["how_to_learn"]
    assert said["learning_now"][0]["title"] == "Olhos" and ctx.opened == []


@pytest.mark.asyncio
async def test_a_song_she_lacks_is_offered_to_learn_sg12(ctx):
    for answer in ({"error": "no songs yet"}, {"error": "no song 'X'", "songs": ["Y"]}):
        ctx.songs.answer = answer
        assert "offer to learn" in (await ctx.tool("sing", song="X"))["note"]
    ctx.songs.answer = {"error": "you can sing only in a voice conversation"}
    assert "note" not in await ctx.tool("sing", song="X")
    ctx.songs.answer = {"singing": "X", "artist": "Iri"}
    assert "starts by itself" in (await ctx.tool("sing"))["note"]
    assert await ctx.tool("sing", stop=True) == {"stopped": True}
    assert ctx.songs.asked == ["X", "X", "X", ""]


@pytest.mark.asyncio
async def test_she_opens_the_place_to_choose_the_file_sg13(ctx, monkeypatch):
    said = await ctx.tool("learn_song", open_now=True)
    assert said["opened"] and ctx.opened == [("file", "Вот здесь")]
    ctx.app_here = False  # Discord, a speaker
    said = await ctx.tool("learn_song", open_now=True)
    assert "in words" in said["note"] and "Apps, Songs" in said["how_to_learn"]
    monkeypatch.setattr(setup, "ready", lambda studio: False)
    ctx.app_here = True
    assert "8 GB" in (await ctx.tool("learn_song", open_now=True))["note"]
    assert ctx.opened[-1][0] == "models"
    ctx.songs.sample = None
    assert "cannot" in await ctx.tool("learn_song", open_now=True) and len(ctx.opened) == 3


@pytest.mark.asyncio
async def test_a_file_from_the_chat_is_queued_sg14(ctx, monkeypatch):
    received = ctx.data_dir / "received"
    wav(received / "3f9a1c02-Iri_-_Olhos.wav", 21)
    said = await ctx.tool("learn_song", file="3f9a1c02-Iri_-_Olhos.wav")
    assert (said["queued"], said["artist"]) == ("Olhos", "Iri") and ctx.started == ["learn"]
    assert not list(received.iterdir())
    assert "send it again" in (await ctx.tool("learn_song", file="gone.mp3"))["error"]
    wav(received / "short.wav", 5)
    assert "20 seconds" in (await ctx.tool("learn_song", file="short.wav"))["error"]
    monkeypatch.setattr(setup, "ready", lambda studio: False)
    wav(received / "b.wav", 21)
    said = await ctx.tool("learn_song", file="b.wav", title="Coroa")
    assert said["queued"] == "Coroa" and "8 GB" in said["note"]


@pytest.mark.asyncio
async def test_a_reload_goes_on_soon_and_keeps_the_list_sg5(ctx):
    """Core reloads plugins on a change in Settings; the song waited for the ten-minute clock."""
    await learn(ctx)
    ctx.started.clear()
    singing.register(ctx)
    await ctx.unload()
    await asyncio.sleep(0)
    assert ctx.started == ["learn"]
    assert [s["title"] for s in ctx.songs.shown] == ["Olhos"]


@pytest.mark.asyncio
async def test_a_crash_says_how_the_program_ended_sg18(ctx):
    """On Windows it died with 0xC0000005 and neither the page nor the log said so."""
    from loguru import logger

    lines = []
    sink = logger.add(lines.append, level="WARNING")
    (ctx.data_dir / "crash").touch()
    await learn(ctx)
    await ctx.jobs["learn"]({})
    logger.remove(sink)
    [song] = (await ctx.page({}))["songs"]
    assert (song["state"], song["problem"], song["code"]) == ("failed", "failed", "77")
    assert "exit code 77" in lines[-1] and "dll is gone" in lines[-1]
    assert lessons_module.exit_code(3221225477) == "0xC0000005"
    assert "s.code" in ctx.apps["songs"][1]


@pytest.mark.asyncio
async def test_a_failed_song_is_tried_again_or_removed_sg18(ctx):
    crash = ctx.data_dir / "crash"
    crash.touch()
    await learn(ctx)
    await ctx.jobs["learn"]({})
    [song] = (await ctx.page({}))["songs"]
    assert song["again"] is True
    crash.unlink()
    ctx.started.clear()
    view = await ctx.page({"op": "again", "id": song["id"]})
    assert [(s["state"], s["code"]) for s in view["songs"]] == [("waiting", None)]
    assert ctx.started == ["learn"]
    await ctx.jobs["learn"]({})
    assert ctx.songs.songs == [("Olhos", "Iri", "aiko")]

    crash.touch()
    await learn(ctx, title="Luz")
    await ctx.jobs["learn"]({})
    [song] = (await ctx.page({}))["songs"]
    assert (await ctx.page({"op": "cancel", "id": song["id"]}))["songs"] == []
    assert not list((ctx.data_dir / "work").iterdir())
    assert (await ctx.page({"op": "again", "id": song["id"]}))["error"] == "failed"


@pytest.mark.asyncio
async def test_a_chat_file_nobody_answered_about_goes_after_an_hour_sg14(ctx):
    received = ctx.data_dir / "received"
    for name, age in (("old.mp3", 2 * 3600), ("new.mp3", 60)):
        (received / name).write_bytes(b"x")
        os.utime(received / name, (time.time() - age,) * 2)
    await ctx.jobs["again"]({})
    assert [p.name for p in received.iterdir()] == ["new.mp3"]


@pytest.mark.asyncio
async def test_how_long_it_takes_depends_on_the_card(ctx):
    for device, words in (
        ("cpu", "from half an hour to a couple of hours"),
        ("cuda", "ten minutes"),
    ):
        await ctx.page({"op": "set", "name": "device", "value": device})
        wav(ctx.data_dir / "received" / "a.wav", 21)
        said = await ctx.tool("learn_song", file="a.wav", title=device)
        assert words in said["note"]
        assert ctx.apps["songs"][1].count(f"{device}: '") >= 5


def test_the_card_is_not_hidden_from_pytorch_sg18():
    """Hidden, PyTorch's CUDA build crashed on Windows, on the processor (home PC 2026-12-26)."""
    studio = Path(lessons_module.__file__).with_name("studio.py").read_text(encoding="utf-8")
    assert "CUDA_VISIBLE_DEVICES" not in studio


def test_a_bare_sing_is_not_a_question_sg17(ctx):
    sing = next(t for t in ctx.tools if t.__name__ == "sing")
    assert "never ask which one" in sing.__doc__ and "хватит" in sing.__doc__


def test_every_place_is_on_the_page_in_five_languages(ctx):
    page = ctx.apps["songs"][1]
    for place, words in ctx.places.items():
        assert f"spot('{place}'" in page and set(words) == {"en", "uk", "ru", "es", "ja"}
    assert set(singing.PROBLEMS) <= set(re.findall(r"(\w+): '", page))


@pytest.mark.asyncio
async def test_the_installer_keeps_everything_in_its_own_folder(tmp_path, monkeypatch):
    """Removed, the plugin leaves nothing in the computer's uv cache."""
    seen = []

    class Done:
        returncode = 0

        async def wait(self):
            return 0

    async def run(argv, env, **_):
        seen.append(env)
        for made in ("cache", "venv"):
            (tmp_path / made).mkdir(exist_ok=True)
        return Done()

    monkeypatch.setattr(setup, "uv_command", lambda: "uv")
    monkeypatch.setattr(setup, "run_quietly", run)
    await setup._packages(tmp_path, tmp_path / "log", lambda size: None)
    assert len(seen) == 2 and not (tmp_path / "cache").exists()
    for env in seen:
        for name in ("UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR"):
            assert Path(env[name]).parent == tmp_path


def test_a_title_with_braces_is_said_as_it_is():
    assert "«{a|b}»" in lessons_module.learned_line("{a|b}", "ru")
    assert lessons_module.learned_line("X", "de").startswith("I have learned")


# ---- the installer (SG2) ------------------------------------------------------


@pytest.mark.asyncio
async def test_a_download_goes_on_from_where_it_stopped_and_is_checked(tmp_path):
    body = bytes(range(256)) * 100
    asked = []

    def serve(request):
        asked.append(request.headers.get("range"))
        start = int(request.headers["range"][6:-1]) if "range" in request.headers else 0
        return httpx.Response(206 if start else 200, content=body[start:])

    good = setup.Model("m", "https://huggingface.co/m", len(body), hashlib.sha256(body).hexdigest())
    (tmp_path / "m.part").write_bytes(body[:1000])
    seen = []
    async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
        await setup.fetch(client, good, tmp_path / "m", seen.append)
        assert asked == ["bytes=1000-"] and seen[-1] == len(body)
        assert (tmp_path / "m").read_bytes() == body
        bad = setup.Model("n", "https://huggingface.co/n", len(body), "0" * 64)
        with pytest.raises(setup.SetupError, match="download"):
            await setup.fetch(client, bad, tmp_path / "n", seen.append)
    assert not (tmp_path / "n").exists() and not (tmp_path / "n.part").exists()


def test_only_the_needed_source_is_unpacked(tmp_path):
    with zipfile.ZipFile(tmp_path / "s.zip", "w") as z:
        z.writestr("Repo-1/soulxsinger/a.py", "a")
        z.writestr("Repo-1/webui.py", "no")
        z.writestr("Repo-1/soulxsinger/../../../evil.py", "no")
    setup.unpack_source(tmp_path / "s.zip", tmp_path / "source")
    assert [p.name for p in (tmp_path / "source").rglob("*") if p.is_file()] == ["a.py"]


def test_the_packages_are_pinned_and_windows_gets_the_card_build():
    plain = setup.requirements(True, "linux")
    assert all("==" in line for line in plain.split("\n") if line)
    card = setup.requirements(True, "win32")
    assert "torch==2.14.0+cu126" in card and card.startswith("--extra-index-url")
    assert "+cu126" not in setup.requirements(False, "win32")


def test_a_child_program_never_gets_cores_keys(monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "secret")
    assert "SOME_API_KEY" not in setup.child_env()


@pytest.mark.asyncio
async def test_no_room_is_said_before_any_download(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "NEEDS_BYTES", 10**18)
    with pytest.raises(setup.SetupError, match="no_space"):
        await setup.install(tmp_path / "studio", lambda done: None)


def test_every_problem_has_words_in_five_languages():
    page = (ROOT / "server/singing/page.html").read_text(encoding="utf-8")
    code = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "server/singing").glob("*.py"))
    codes = set(re.findall(r'(?:BadSong|SetupError|StudioError)\("(\w+)"\)', code))
    assert {"no_voice", "bad_file", "no_space"} <= codes
    for one in codes | {"failed", "busy", "too_big"}:
        assert len(re.findall(rf"\b{one}: '", page)) == 5 + (one == "failed") * 5, one


def test_the_page_uses_only_known_colours():
    page = (ROOT / "server/singing/page.html").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-f]{3,6}\b", page.split("</style>")[0])
    assert (
        json.loads((ROOT.parents[1] / "plugins/singing/plugin.json").read_text())["id"] == "singing"
    )


# ---- the second step of the install (SG18) ------------------------------------


def _no_models(ctx, monkeypatch):
    """The plugin just installed: the page the app opens by itself."""
    monkeypatch.setattr(setup, "ready", lambda studio: False)
    singing.register(ctx)
    return ctx.apps["models"][2]


@pytest.mark.asyncio
async def test_right_after_the_install_it_offers_the_models_sg18(ctx, monkeypatch):
    assert ctx.next_step == ""  # they are there: nothing is asked
    page = _no_models(ctx, monkeypatch)
    title, html, _, shelf = ctx.apps["models"]
    assert (
        ctx.next_step == "models" and shelf == "setup" and title["ru"] == "Скачать модели для пения"
    )
    assert "const SETUP = true;" in html and "const SETUP = false;" in ctx.apps["songs"][1]
    room = (await page({}))["setup"]
    # The roomiest disk is proposed, not the small one the system is on.
    assert (room["disk"], room["needs"]) == ("/big", 14)
    assert room["disks"][0] == {"path": "/", "free": 19, "fits": True}
    ctx.found[0] = PluginDisk("/", 9 * GB, 200 * GB, True)
    assert not (await page({}))["setup"]["disks"][0]["fits"]
    assert ctx.started == []  # nothing is downloaded unasked


@pytest.mark.asyncio
async def test_the_models_go_to_the_chosen_disk_and_the_step_goes_when_they_are_there(
    ctx, monkeypatch
):
    page = _no_models(ctx, monkeypatch)
    seen, made = [], []

    async def install(studio, progress):
        for step in (1, 2):
            progress(step, 0.404)
            seen.append((ctx.status["text"]["en"][:11], ctx.status["progress"]))
        made.append(studio)
        monkeypatch.setattr(setup, "ready", lambda studio: True)

    monkeypatch.setattr(setup, "install", install)
    view = await page({"op": "install", "disk": "/big"})
    assert view["setup"]["wanted"] and view["setup"]["disks"] == [] and ctx.started == ["learn"]
    assert ctx.status["text"]["en"].startswith("Step 1 of 2")
    await ctx.jobs["learn"]({})
    assert made == [Path("/big/studio")] and seen == [("Step 1 of 2", 0.4), ("Step 2 of 2", 0.4)]
    assert (ctx.next_step, ctx.status) == ("", {})


@pytest.mark.asyncio
async def test_a_disk_it_may_not_write_to_and_a_failed_download_are_said(ctx, monkeypatch):
    page = _no_models(ctx, monkeypatch)
    view = await page({"op": "install", "disk": "/locked"})
    assert view["setup"]["problem"] == "disk" and not view["setup"]["wanted"]

    async def install(studio, progress):
        raise setup.SetupError("download")

    monkeypatch.setattr(setup, "install", install)
    await page({"op": "install", "disk": "/big"})
    await ctx.jobs["learn"]({})
    assert (await page({}))["setup"]["problem"] == "download"
    assert ctx.status["error"] and ctx.next_step == "models"


@pytest.mark.asyncio
async def test_a_download_cut_short_goes_on_where_it_was(ctx, monkeypatch):
    page = _no_models(ctx, monkeypatch)
    models = ctx.data_dir / "studio" / "models"
    models.mkdir(parents=True)
    (models / "sing.pt.part").write_bytes(b"x" * 4096)
    monkeypatch.setattr(setup, "NEEDS_BYTES", 19 * GB + 4096)
    room = (await page({}))["setup"]
    assert room["disk"] == "/" and room["disks"][0]["fits"]


@pytest.mark.asyncio
async def test_after_a_stop_the_step_and_percent_are_there_from_the_first_second_sg20(
    ctx, monkeypatch
):
    """Up to 4 s of «step 1» with no percent, until the installer had looked around."""
    page = _no_models(ctx, monkeypatch)

    async def install(studio, progress):
        progress(2, 0.54)
        await asyncio.Event().wait()

    monkeypatch.setattr(setup, "install", install)
    await page({"op": "install", "disk": "/big"})
    job = asyncio.ensure_future(ctx.jobs["learn"]({}))
    while ctx.status.get("progress") != 0.54:
        await asyncio.sleep(0.01)
    await page({"op": "stop_install"})
    await job
    assert not (await page({}))["setup"]["wanted"]

    view = await page({"op": "install", "disk": "/big"})
    assert (view["setup"]["step"], view["setup"]["done"]) == (2, 0.54)
    assert ctx.status["text"]["en"].startswith("Step 2 of 2") and ctx.status["progress"] == 0.54

    await page({"op": "stop_install"})
    view = await page({"op": "install", "disk": "/other"})  # nothing is there yet
    assert (view["setup"]["step"], view["setup"]["done"]) == (1, None)


class Net:
    def __init__(self, **_): ...
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_): ...
    async def get(self, url):
        return SimpleNamespace(raise_for_status=lambda: None, content=b"")


@pytest.mark.asyncio
async def test_the_bar_moves_while_the_packages_come_sg19(tmp_path, monkeypatch):
    """It stood at zero for minutes: PyTorch alone is over 2 GB."""
    seen, free = [], [100 * GB]

    class Uv:
        returncode = 0

        async def wait(self):
            for gone in (1, 1, -3, 4, 90):  # another program freed 3 GB, then filled the disk
                free[0] -= gone * GB
                await asyncio.sleep(0.03)
            return 0

    async def run(argv, **_):
        return Uv()

    async def fetch(client, model, to, moved):
        moved(model.size)

    monkeypatch.setattr(setup, "uv_command", lambda: "uv")
    monkeypatch.setattr(setup, "run_quietly", run)
    monkeypatch.setattr(setup, "fetch", fetch)
    monkeypatch.setattr(setup, "unpack_source", lambda archive, to: None)
    monkeypatch.setattr(setup, "LOOK_S", 0.01)
    monkeypatch.setattr(setup.httpx, "AsyncClient", Net)
    monkeypatch.setattr(setup.shutil, "disk_usage", lambda _: SimpleNamespace(free=free[0]))
    (tmp_path / "venv").mkdir()
    (tmp_path / "cache").mkdir()
    (tmp_path / "cache" / "left").write_bytes(b"x" * 4096)  # by a try before this one
    await setup.install(tmp_path, lambda step, done: seen.append((step, done)))
    first = [done for step, done in seen if step == 1]
    assert 0 < first[0] < 0.01 and len({round(x, 2) for x in first}) >= 3
    assert seen == sorted(seen) and seen[-1] == (2, 1.0)


@pytest.mark.asyncio
async def test_packages_that_are_in_are_not_downloaded_again_sg20(tmp_path, monkeypatch):
    """Stopped among the models, PyTorch came anew from zero (home PC 2026-12-26)."""
    runs, code = [], [0]

    async def run(argv, **_):
        runs.append(argv[1])
        python = setup.python_of(tmp_path)
        python.parent.mkdir(parents=True, exist_ok=True)
        python.touch()
        (tmp_path / "cache").mkdir(exist_ok=True)

        async def wait():
            return code[0]

        return SimpleNamespace(returncode=code[0], wait=wait)

    monkeypatch.setattr(setup, "uv_command", lambda: "uv")
    monkeypatch.setattr(setup, "run_quietly", run)
    code[0] = 1
    with pytest.raises(setup.SetupError, match="packages"):
        await setup._packages(tmp_path, tmp_path / "log", lambda size: None)
    assert not setup.has_packages(tmp_path) and (tmp_path / "cache").exists()
    code[0] = 0
    runs.clear()
    for _ in range(2):
        await setup._packages(tmp_path, tmp_path / "log", lambda size: None)
        assert runs == ["venv", "pip"] and not (tmp_path / "cache").exists()
    # They count for the room the rest needs, and another list of packages is installed anew.
    assert setup.downloaded(tmp_path) == setup.programs_size(setup.has_card())
    monkeypatch.setattr(setup, "requirements", lambda *_: "torch==3")
    assert not setup.has_packages(tmp_path)


@pytest.mark.asyncio
async def test_after_one_song_the_time_is_this_computers_own_sg21(ctx, monkeypatch):
    assert (await learn(ctx))["pace"] is None
    lessons = ctx.jobs["learn"].__self__
    await ctx.jobs["learn"]({})
    # The stand-in began at 10 %: kept from before a restart, it says nothing of the pace.
    assert lessons.pace == {}
    lessons._measured("cpu", 40.0)
    assert (await ctx.page({}))["pace"] == 40.0
    wav(ctx.data_dir / "received" / "b.wav", 21)
    assert "about 14 minutes" in (await ctx.tool("learn_song", file="b.wav", title="Luz"))["note"]
    await ctx.page({"op": "set", "name": "device", "value": "cuda"})
    assert (await ctx.page({}))["pace"] is None  # the card has a pace of its own
    assert lessons_module.Lessons(ctx).pace == {"cpu": 40.0}


@pytest.mark.asyncio
async def test_a_second_download_starts_from_what_is_there_sg20(tmp_path, monkeypatch):
    """The bar fell from 96 % to 54 % until the first bytes came (home PC 2026-12-26)."""
    seen = []

    async def packages(studio, log, moved): ...

    async def fetch(client, model, to, moved):
        moved(model.size)

    models = tuple(setup.Model(f"{n}.pt", "", 1000, "") for n in range(2))
    monkeypatch.setattr(setup, "MODELS", models)
    monkeypatch.setattr(setup, "programs_size", lambda *_: 1000)
    monkeypatch.setattr(setup, "NEEDS_BYTES", 0)
    monkeypatch.setattr(setup, "_packages", packages)
    monkeypatch.setattr(setup, "fetch", fetch)
    monkeypatch.setattr(setup, "unpack_source", lambda archive, to: None)
    monkeypatch.setattr(setup.httpx, "AsyncClient", Net)
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "0.pt").write_bytes(b"x" * 1000)
    (tmp_path / "models" / "1.pt.part").write_bytes(b"x" * 500)
    await setup.install(tmp_path, lambda step, done: seen.append((step, round(done, 2))))
    assert seen[0] == (2, 0.83) and seen[-1] == (2, 1.0)
    assert seen == sorted(seen)  # 1.1.3 fell back while it checked the first model


def test_the_time_left_is_counted_from_the_first_step_sg21():
    """Home PC 2026-12-27: 3.5 % at 136 s, then as much every 32 s, 995 s in all."""
    # At 7 % (168 s) 827 s were left; from the start of the program it said 4,464.
    assert lessons_module.left(0.035, 32, 0.07) == 850
    assert lessons_module.left(0.315, 286, 0.35) == 590  # 573 were
    assert lessons_module.left(0.0, 0, 0.035) is None


def test_a_long_piece_shows_its_steps_sg21(monkeypatch):
    """A song of 30 s stood at 35 % for ten minutes, to its very end."""
    from singing import studio as program

    seen = []
    monkeypatch.setattr(program, "progress", lambda step, share: seen.append(share))
    for name in ("piece", "pieces", "runs"):
        monkeypatch.setattr(program._Counter, name, getattr(program._Counter, name))
    for _ in range(2 * program.STEPS):  # one short piece: the model does not loop at all
        program._Counter.step(None, None, None)
    assert len(seen) == 2 * program.STEPS and seen == sorted(seen) and seen[-1] == 1.0
    seen.clear()
    for _ in program._Counter(range(3)):
        for _ in range(2 * program.STEPS):
            program._Counter.step(None, None, None)
    assert seen == sorted(seen) and 0 < seen[0] < 0.02 and seen[-1] == 1.0
