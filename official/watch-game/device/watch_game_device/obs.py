"""Our own copy of OBS: fetched, set up, started, asked for pictures, closed.

The person's own OBS, its scenes and its stream key are never touched. This
copy is the official zip, its version and hash pinned below, unpacked in the
plugin's folder and started with `--portable`, so all it writes stays there.
Nothing is streamed or recorded: OBS only draws the game, and gives a small
JPEG when asked over obs-websocket on this PC alone, behind a password made
up anew at every start and never written to a log.

The game is captured by Windows (Windows Graphics Capture), or its screen is.
Never by OBS's "Game Capture", which puts a library into the game.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import json
import secrets
import shutil
import socket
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
SOURCE = "Aiko picture"
NOT_READY = 207

Say = Callable[[str, float | None], None]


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


def configure(config: Path, *, port: int, password: str) -> None:
    """Write OBS's settings anew: no questions at the start, no update, our door only."""
    shutil.rmtree(config, ignore_errors=True)
    profile = config / "basic" / "profiles" / "Aiko"
    door = config / "plugin_config" / "obs-websocket"
    profile.mkdir(parents=True)
    door.mkdir(parents=True)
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
    (door / "config.json").write_text(
        json.dumps(
            {
                "alerts_enabled": False,
                "auth_required": True,
                "first_load": False,
                "server_enabled": True,
                "server_password": password,
                "server_port": port,
            }
        ),
        encoding="utf-8",
    )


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


def _hash(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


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
        self._socket: Any = None
        self._asked = 0
        self._turn = asyncio.Lock()
        self._kind = ""

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    async def start(self) -> None:
        """Start it and open its door. Raises `ObsError`."""
        command, cwd, config = self._command(self._root)
        port, password = _free_port(), secrets.token_urlsafe(24)
        await asyncio.to_thread(configure, config, port=port, password=password)
        try:
            self._process = subprocess.Popen(
                command,
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as e:
            raise ObsError("start", str(e)) from e
        _leave_with_us(self._process)
        try:
            async with asyncio.timeout(START_S):
                await self._open(port, password)
        except TimeoutError as e:
            await self.close()
            raise ObsError("start", "its door did not open in time") from e
        except ObsError:
            await self.close()
            raise

    async def _open(self, port: int, password: str) -> None:
        from websockets.asyncio.client import connect
        from websockets.exceptions import WebSocketException

        while True:
            if not self.running:
                raise ObsError("start", "it closed by itself")
            try:
                self._socket = await connect(
                    f"ws://127.0.0.1:{port}", max_size=None, proxy=None, compression=None
                )
                hello = json.loads(await self._socket.recv())["d"]["authentication"]
                secret = _hash(_hash(password + hello["salt"]) + hello["challenge"])
                await self._send(
                    1, {"rpcVersion": 1, "eventSubscriptions": 0, "authentication": secret}
                )
                await self._socket.recv()
                break
            except (OSError, WebSocketException):
                await asyncio.sleep(0.2)
        # The door opens before OBS itself is ready.
        while (await self._ask("GetVersion"))[0].get("code") == NOT_READY:
            await asyncio.sleep(0.2)

    async def _send(self, op: int, data: dict[str, Any]) -> None:
        await self._socket.send(json.dumps({"op": op, "d": data}))

    async def _ask(self, kind: str, **data: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        """One question and its answer; the door takes one at a time."""
        async with self._turn:
            if self._socket is None:
                raise ObsError("lost", "it is not running")
            self._asked += 1
            wanted = str(self._asked)
            try:
                async with asyncio.timeout(ASK_S):
                    await self._send(
                        6, {"requestType": kind, "requestId": wanted, "requestData": data}
                    )
                    while True:  # an answer given up on earlier may come first
                        reply = json.loads(await self._socket.recv())
                        if reply.get("op") == 7 and reply["d"].get("requestId") == wanted:
                            break
            except Exception as e:
                raise ObsError("lost", f"{kind}: {e!r}") from e
        return reply["d"]["requestStatus"], reply["d"].get("responseData") or {}

    async def _must(self, kind: str, **data: Any) -> dict[str, Any]:
        status, answer = await self._ask(kind, **data)
        if not status.get("result"):
            raise ObsError("lost", f"{kind}: {status.get('comment') or status.get('code')}")
        return answer

    async def capture_window(self, title: str, app: str) -> None:
        """Take one program's window. Raises `ObsError("no_window")` when OBS has none."""
        items = await self._source(
            "window_capture", "window", {"method": 2, "cursor": False, "client_area": True}
        )
        # The value is title:class:program, with `:` and `#` in each written as codes.
        same = [v for _, v in items if v.rsplit(":", 1)[-1].lower() == app.lower()]
        titled = [v for v in same if _plain(v.split(":", 1)[0]) == title]
        if not same:
            raise ObsError("no_window", app)
        await self._pick("window", (titled or same)[0])

    async def capture_screen(self, left: int, top: int) -> None:
        """Take the whole screen whose corner is there."""
        items = await self._source("monitor_capture", "monitor_id", {"capture_cursor": False})
        here = [v for name, v in items if f"@ {left},{top}" in name]
        if not here:
            raise ObsError("no_window", f"no screen at {left},{top}")
        await self._pick("monitor_id", here[0])

    async def _source(self, kind: str, item: str, settings: dict[str, Any]) -> list[tuple]:
        if self._kind != kind:
            if self._kind:
                await self._must("RemoveInput", inputName=SOURCE)
                await asyncio.sleep(0.3)  # OBS lets go of a name a moment later
            scene = (await self._must("GetSceneList"))["currentProgramSceneName"]
            await self._must(
                "CreateInput",
                sceneName=scene,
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
        status, answer = await self._ask(
            "GetSourceScreenshot",
            sourceName=SOURCE,
            imageFormat="jpg",
            imageWidth=width,
            imageCompressionQuality=70,
        )
        if not status.get("result"):
            return None
        return base64.b64decode(answer["imageData"].split(",", 1)[1])

    async def close(self) -> None:
        """Ask it to close, and by force only when it does not."""
        door, self._socket, self._kind = self._socket, None, ""
        if door is not None:
            with contextlib.suppress(Exception):
                await door.close()
        process, self._process = self._process, None
        if process is None or process.poll() is not None:
            return
        await asyncio.to_thread(_ask_to_close, process)
        try:
            await asyncio.to_thread(process.wait, CLOSE_S)
        except subprocess.TimeoutExpired:
            process.kill()
            await asyncio.to_thread(process.wait, CLOSE_S)


def _plain(text: str) -> str:
    return text.replace("#3A", ":").replace("#22", "#")


def _ask_to_close(process: subprocess.Popen) -> None:
    if sys.platform != "win32":
        process.terminate()
        return
    subprocess.run(
        ["taskkill", "/PID", str(process.pid)],
        capture_output=True,
        check=False,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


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
