"""Our own copy of OBS: fetched, set up, started, asked for pictures, closed.

The person's own OBS, its scenes and its stream key are never touched. This
copy is the official zip, its version and hash pinned below, unpacked in the
plugin's folder and started with `--portable`, so all it writes stays there.
Nothing is streamed or recorded: OBS only draws the game, and gives a small
JPEG when asked.

OBS opens no port: obs-websocket would listen on every network, and Windows
would ask the person about the firewall. Instead `door.lua`, a script inside
this OBS, calls the app on 127.0.0.1 with a token made up anew at every start,
and hands the questions to obs-websocket within the process.

The game is captured by Windows (Windows Graphics Capture), or its screen is.
Never by OBS's "Game Capture", which puts a library into the game: its files
are deleted from the copy, so that OBS cannot put them on the PC either (it
registers a Vulkan layer for every game of the user at its start).
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import json
import secrets
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any

VERSION = "33.0.1"
URL = (
    "https://github.com/obsproject/obs-studio/releases/download/"
    f"{VERSION}/OBS-Studio-{VERSION}-Windows-x64.zip"
)
SHA256 = "0d9436451c2d772b33428e3fdae9776f071895c335de17283176306fb72651d3"
# Room for the zip and for what is in it.
NEEDS_BYTES = 1024**3
START_S = 40.0
ASK_S = 5.0
CLOSE_S = 6.0
# OBS draws its own canvas small and slowly: nobody looks at it.
CANVAS = (1280, 720)
CANVAS_FPS = 10
SCENE = "Aiko"
SOURCE = "Aiko picture"
OK, NOT_READY = 100, 207
# What OBS puts into games or uses to do so.
INTO_GAMES = (
    "graphics-hook*",
    "obs-vulkan*",
    "inject-helper*",
    "get-graphics-offsets*",
)

DOOR = Path(__file__).with_name("door.lua")

Say = Callable[[str, float | None], None]


# A program may take the front for some seconds after it was created, and the hidden
# window of OBS did: the game heard that it was left, and was back 0.1 s later. Created
# asleep and woken after this long it never did (20 starts of 20, 2026-12-30, WG25).
ASLEEP_S = 8.0
CREATE_SUSPENDED = 0x4


class ObsError(Exception):
    """What went wrong, as a code for the page: `disk`, `download`, `changed`,
    `start`, `lost`, `no_window`."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


# ---- the copy --------------------------------------------------------------------


def folder(data: Path) -> Path:
    return data / "obs" / VERSION


def installed(data: Path) -> bool:
    return (folder(data) / ".complete").exists()


def install(data: Path, say: Say, *, url: str = URL, sha256: str = SHA256) -> None:
    """Download and unpack it. Blocking; raises `ObsError`."""
    root = data / "obs"
    root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(root).free < NEEDS_BYTES:
        raise ObsError("disk", "less than 1 GB is free")
    archive = root / "obs.zip.part"
    try:
        _download(url, sha256, archive, say)
        say("unpacking", None)
        target = root / "unpacking"
        shutil.rmtree(target, ignore_errors=True)
        _unpack(archive, target)
        for pattern in INTO_GAMES:
            for file in list(target.rglob(pattern)):
                file.unlink()
        (target / ".complete").write_text(VERSION, encoding="utf-8")
        for old in root.iterdir():
            if old.is_dir() and old != target:
                shutil.rmtree(old, ignore_errors=True)
        target.replace(folder(data))
    except OSError as e:
        raise ObsError("download", str(e)) from e
    finally:
        archive.unlink(missing_ok=True)


def _download(url: str, sha256: str, to: Path, say: Say) -> None:
    digest, got = hashlib.sha256(), 0
    say("downloading", 0.0)
    with urllib.request.urlopen(url, timeout=30) as answer, to.open("wb") as out:
        size = int(answer.headers.get("Content-Length") or 0)
        shown = 0.0
        while chunk := answer.read(1 << 18):
            out.write(chunk)
            digest.update(chunk)
            got += len(chunk)
            if size and got / size - shown >= 0.01:
                shown = got / size
                say("downloading", shown)
    if digest.hexdigest() != sha256:
        raise ObsError("changed", "the download is not the file this plugin was checked with")


def _unpack(archive: Path, target: Path) -> None:
    with zipfile.ZipFile(archive) as zipped:
        for info in zipped.infolist():
            path = PurePosixPath(info.filename)
            if path.is_absolute() or ".." in path.parts or "\\" in info.filename:
                raise ObsError("changed", f"{info.filename}: outside the folder")
        zipped.extractall(target)


def configure(config: Path, *, port: int, token: str, front: int = 0) -> None:
    """Write OBS's settings anew: no questions at the start, no update, our script only.

    Args:
        config: The folder of its settings.
        port: Where the app waits for its call.
        token: What it says first.
        front: The window in front now, which OBS gives the front back to.
    """
    shutil.rmtree(config, ignore_errors=True)
    profile = config / "basic" / "profiles" / "Aiko"
    scenes = config / "basic" / "scenes"
    door = config / "plugin_config" / "obs-websocket"
    for made in (profile, scenes, door):
        made.mkdir(parents=True)
    settings = (
        "[General]\nFirstRun=true\nEnableAutoUpdates=false\nConfirmOnExit=false\n"
        "[Basic]\nProfile=Aiko\nProfileDir=Aiko\nSceneCollection=Aiko\nSceneCollectionFile=Aiko\n"
        "[BasicWindow]\nSysTrayEnabled=true\nSysTrayWhenStarted=true\n"
        "SysTrayMinimizeToTray=true\nPreviewEnabled=false\n"
    )
    for name in ("global.ini", "user.ini"):
        (config / name).write_text(settings, encoding="utf-8")
    width, height = CANVAS
    (profile / "basic.ini").write_text(
        f"[General]\nName=Aiko\n[Video]\nBaseCX={width}\nBaseCY={height}\nOutputCX={width}\n"
        f"OutputCY={height}\nFPSType=1\nFPSInt={CANVAS_FPS}\n",
        encoding="utf-8",
    )
    script = {
        "path": DOOR.as_posix(),
        "settings": {"port": port, "token": token, "front": front},
    }
    scene = {
        "name": "Aiko",
        "current_scene": SCENE,
        "current_program_scene": SCENE,
        "scene_order": [{"name": SCENE}],
        "sources": [
            {
                "id": "scene",
                "versioned_id": "scene",
                "name": SCENE,
                "settings": {"items": []},
            }
        ],
        "modules": {"scripts-tool": [script]},
    }
    (scenes / "Aiko.json").write_text(json.dumps(scene), encoding="utf-8")
    closed = {"server_enabled": False, "first_load": False, "alerts_enabled": False}
    (door / "config.json").write_text(json.dumps(closed), encoding="utf-8")


def windows_command(root: Path) -> tuple[list[str], Path, Path]:
    """What starts it, where, and the folder its settings are in."""
    bin_dir = root / "bin" / "64bit"
    command = [
        str(bin_dir / "obs64.exe"),
        "--portable",
        "--multi",
        "--minimize-to-tray",
        "--disable-updater",
        "--disable-missing-files-check",
    ]
    return command, bin_dir, root / "config" / "obs-studio"


# ---- the running one ----------------------------------------------------------------


class Obs:
    """One running copy, and the only door to it."""

    def __init__(self, root: Path, *, command=windows_command):
        """Prepare it; nothing runs until `start`.

        Args:
            root: The unpacked copy.
            command: Says how it is started; injectable for tests.
        """
        self._root = root
        self._command = command
        self._process: subprocess.Popen | None = None
        self._listener: asyncio.Server | None = None
        self._in: asyncio.StreamReader | None = None
        self._out: asyncio.StreamWriter | None = None
        self._asked = 0
        self._turn = asyncio.Lock()
        self._kind = ""
        self._asleep = False

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    async def start(self) -> None:
        """Start it and wait for its call. Raises `ObsError`."""
        command, cwd, config = self._command(self._root)
        token = secrets.token_urlsafe(24)
        called = asyncio.Event()

        async def answer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            said = b""
            with contextlib.suppress(OSError, ValueError, TimeoutError):
                said = await asyncio.wait_for(reader.readline(), ASK_S)
            if called.is_set() or not secrets.compare_digest(said.strip(), token.encode()):
                writer.close()
                return
            self._in, self._out = reader, writer
            called.set()

        self._listener = await asyncio.start_server(answer, "127.0.0.1", 0)
        port = self._listener.sockets[0].getsockname()[1]
        try:
            await asyncio.to_thread(configure, config, port=port, token=token, front=_front())
            self._process = subprocess.Popen(
                command,
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_SUSPENDED if sys.platform == "win32" else 0,
            )
        except OSError as e:
            await self.close()
            raise ObsError("start", str(e)) from e
        _leave_with_us(self._process)
        if sys.platform == "win32":
            self._asleep = True
            await asyncio.sleep(ASLEEP_S)
            if not _wake(self._process):
                await self.close()
                raise ObsError("start", "it could not be woken")
            self._asleep = False
        try:
            async with asyncio.timeout(START_S):
                while not called.is_set():
                    if not self.running:
                        raise ObsError("start", "it closed by itself")
                    await asyncio.sleep(0.05)
                # It calls before it is ready itself.
                while (await self._ask("GetVersion"))[0] == NOT_READY:
                    await asyncio.sleep(0.2)
        except TimeoutError as e:
            await self.close()
            raise ObsError("start", "it did not call in time") from e
        except ObsError:
            await self.close()
            raise
        self._listener.close()  # one caller is all there is

    async def _ask(self, kind: str, **data: Any) -> tuple[int, dict[str, Any] | str]:
        """One question: the status, and the answer or what was wrong. One at a time."""
        async with self._turn:
            if self._in is None or self._out is None:
                raise ObsError("lost", "it is not running")
            self._asked += 1
            wanted = str(self._asked).encode()
            try:
                async with asyncio.timeout(ASK_S):
                    self._out.write(wanted + f"\t{kind}\t{json.dumps(data)}\n".encode())
                    await self._out.drain()
                    while True:  # an answer given up on earlier may come first
                        told = await self._in.readline()
                        number, status, length = told.split(b"\t")
                        text = await self._in.readexactly(int(length))
                        if number == wanted:
                            break
            except Exception as e:
                raise ObsError("lost", f"{kind}: {e!r}") from e
        if int(status) != OK:
            return int(status), text.decode("utf-8", "replace")
        return OK, json.loads(text or b"{}")

    async def _must(self, kind: str, **data: Any) -> dict[str, Any]:
        status, answer = await self._ask(kind, **data)
        if not isinstance(answer, dict):
            raise ObsError("lost", f"{kind}: {answer or status}")
        return answer

    async def capture_window(self, title: str, app: str) -> None:
        """Take one program's window. Raises `ObsError("no_window")` when OBS has none."""
        items = await self._source(
            "window_capture",
            "window",
            {"method": 2, "cursor": False, "client_area": True},
        )
        # The value is title:class:program, with `:` and `#` in each written as codes.
        same = [v for _, v in items if v.rsplit(":", 1)[-1].lower() == app.lower()]
        titled = [v for v in same if _plain(v.split(":", 1)[0]) == title]
        if not same:
            raise ObsError("no_window", app)
        await self._pick("window", (titled or same)[0])

    async def capture_screen(self, left: int, top: int) -> None:
        """Take the whole screen whose corner is there."""
        items = await self._source(
            "monitor_capture", "monitor_id", {"method": 2, "capture_cursor": False}
        )
        here = [v for name, v in items if f"@ {left},{top}" in name]
        if not here:
            raise ObsError("no_window", f"no screen at {left},{top}")
        await self._pick("monitor_id", here[0])

    async def _source(self, kind: str, item: str, settings: dict[str, Any]) -> list[tuple]:
        if self._kind != kind:
            if self._kind:
                await self._must("RemoveInput", inputName=SOURCE)
                await asyncio.sleep(0.3)  # OBS lets go of a name a moment later
            await self._must(
                "CreateInput",
                sceneName=SCENE,
                inputName=SOURCE,
                inputKind=kind,
                inputSettings=settings,
            )
            self._kind = kind
        listed = await self._must(
            "GetInputPropertiesListPropertyItems", inputName=SOURCE, propertyName=item
        )
        return [
            (str(i.get("itemName")), str(i.get("itemValue")))
            for i in listed["propertyItems"]
            if i.get("itemEnabled", True) and str(i.get("itemValue")) not in ("", "DUMMY")
        ]

    async def _pick(self, item: str, value: str) -> None:
        await self._must("SetInputSettings", inputName=SOURCE, inputSettings={item: value})

    async def picture(self, width: int) -> bytes | None:
        """The game now as a JPEG, or None while OBS has no picture of it."""
        _, answer = await self._ask(
            "GetSourceScreenshot",
            sourceName=SOURCE,
            imageFormat="jpg",
            imageWidth=width,
            imageCompressionQuality=70,
        )
        if not isinstance(answer, dict):
            return None
        return base64.b64decode(answer["imageData"].split(",", 1)[1])

    async def close(self) -> None:
        """Ask it to close, and by force only when it does not."""
        if self._listener is not None:
            self._listener.close()
        door, self._in, self._out, self._kind = self._out, None, None, ""
        if door is not None:
            door.close()
        process = self._process
        if process is None or process.poll() is not None:
            return
        if self._asleep:  # it hears nothing, and has nothing to put away
            process.kill()
        else:
            await asyncio.to_thread(_ask_to_close, process)
        try:
            await asyncio.to_thread(process.wait, CLOSE_S)
        except subprocess.TimeoutExpired:
            process.kill()
            await asyncio.to_thread(process.wait, CLOSE_S)


def _front() -> int:
    """The handle of the window in front now, 0 for none."""
    if sys.platform != "win32":
        return 0
    import ctypes

    user32 = ctypes.WinDLL("user32")
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    return user32.GetForegroundWindow() or 0


def _plain(text: str) -> str:
    return text.replace("#3A", ":").replace("#22", "#")


def _wake(process: subprocess.Popen) -> bool:
    """Let a program run that was created asleep."""
    import ctypes
    from ctypes import wintypes

    ntdll = ctypes.WinDLL("ntdll")
    ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
    return ntdll.NtResumeProcess(int(process._handle)) >= 0  # type: ignore[attr-defined]


def _ask_to_close(process: subprocess.Popen) -> None:
    if sys.platform != "win32":
        process.terminate()
        return
    # `taskkill` asked a small helper window of OBS in 10 closes of 14, and OBS was
    # ended by force 6 s later (2026-12-30).
    if _ask_the_main_window(process.pid):
        return
    subprocess.run(
        ["taskkill", "/PID", str(process.pid)],
        capture_output=True,
        check=False,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def _ask_the_main_window(pid: int) -> bool:
    """Ask OBS's own window to close, by its title; False when it has none."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    visit = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [visit, wintypes.LPARAM]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.c_void_p]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.PostMessageW.argtypes = [
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    ]
    asked = []

    def see(hwnd, _more) -> bool:
        owner, title = wintypes.DWORD(), ctypes.create_unicode_buffer(64)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.GetWindowTextW(hwnd, title, len(title)):
            if title.value.startswith("OBS ") and user32.PostMessageW(hwnd, 0x0010, 0, 0):
                asked.append(hwnd)  # WM_CLOSE
        return True

    user32.EnumWindows(visit(see), 0)
    return bool(asked)


# Kept open for as long as this process lives: Windows closes OBS with it.
_jobs: list[int] = []


def _leave_with_us(process: subprocess.Popen) -> None:
    """Have Windows close OBS when the app does, however the app ends."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class Extended(ctypes.Structure):
        _fields_ = [
            ("Basic", Basic),
            ("IoInfo", ctypes.c_uint64 * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = kernel32.CreateJobObjectW(None, None)
    limits = Extended()
    limits.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if job and kernel32.SetInformationJobObject(
        job, 9, ctypes.byref(limits), ctypes.sizeof(limits)
    ):
        kernel32.AssignProcessToJobObject(job, int(process._handle))  # type: ignore[attr-defined]
        _jobs.append(job)
