"""Downloads and installs the Lumine 2 client on the gaming PC, once.

The client is Lumine 2's own Windows program (Apache 2.0). It is fetched at
the same revision the game pod serves, unpacked into the plugin's data folder
(kept between plugin versions), and installed by its own `install.ps1`, which
makes a Python 3.13 environment beside it with uv. Nothing is installed
system-wide and the person's PATH is not touched.

Progress is reported in three parts: the download (to 50%), unpacking (to
55%), and the installer's three steps (to 100%).
"""

from __future__ import annotations

import io
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from collections import deque
from collections.abc import Callable
from pathlib import Path, PurePosixPath

# The same revision as the game pod (`server/game_body/pod.py`): the client
# and the server it talks to come from one commit.
LUMINE_REVISION = "8deaf30de56ff88fa0e8e9b1e6f337991aeb3d43"
ARCHIVE_URL = f"https://codeload.github.com/LumineResearch/Lumine2/zip/{LUMINE_REVISION}"

# The installer's own step markers, and how far each one gets.
STEPS = {"[1/3]": 0.6, "[2/3]": 0.7, "[3/3]": 0.95}

# A zip bigger than this is not the client.
MAX_ARCHIVE_BYTES = 200 * 1024 * 1024

# A line for the plugin's card ({"en", "uk", "ru"}) and how far along (0..1).
Say = Callable[[dict[str, str], "float | None"], None]

DOWNLOADING = {
    "en": "Downloading the Lumine 2 client",
    "uk": "Завантажую клієнт Lumine 2",
    "ru": "Скачиваю клиент Lumine 2",
}
UNPACKING = {"en": "Unpacking the client", "uk": "Розпаковую клієнт", "ru": "Распаковываю клиент"}
INSTALLING = {
    "en": "Installing the client (Python and its packages)",
    "uk": "Встановлюю клієнт (Python і його пакети)",
    "ru": "Устанавливаю клиент (Python и его пакеты)",
}
INSTALLED = {"en": "Installed", "uk": "Встановлено", "ru": "Установлено"}


def client_dir(data_dir: Path) -> Path:
    """Where the client goes for this revision."""
    return data_dir / f"lumine2-{LUMINE_REVISION[:12]}" / "client"


def installed(data_dir: Path) -> bool:
    """Whether the client is downloaded and its installer finished."""
    return (client_dir(data_dir).parent / ".installed").is_file()


def install(data_dir: Path, say: Say, *, fetch=None, run=None) -> Path:
    """Download, unpack and install the client; returns its folder.

    Args:
        data_dir: The plugin's data folder on this PC.
        say: Told what is happening and how far along (0..1).
        fetch: `fetch(url, on_progress)` -> the archive's bytes; injectable.
        run: `run(command, cwd, on_line)` -> exit code; injectable.

    Raises:
        RuntimeError: Anything that stops it, in words for the person.
    """
    target = client_dir(data_dir)
    if installed(data_dir):
        return target
    if sys.platform != "win32" and run is None:
        raise RuntimeError("Lumine 2's client runs on Windows only")

    say(DOWNLOADING, 0.0)
    data = (fetch or _fetch)(ARCHIVE_URL, lambda part: say(DOWNLOADING, part * 0.5))

    say(UNPACKING, 0.5)
    root = target.parent
    if root.exists():
        shutil.rmtree(root)
    _unpack_client(data, root)
    say(UNPACKING, 0.55)

    tail: deque[str] = deque(maxlen=8)

    def on_line(line: str) -> None:
        tail.append(line)
        for marker, part in STEPS.items():
            if marker in line:
                say(INSTALLING, part)

    say(INSTALLING, 0.55)
    command = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(target / "install.ps1"),
    ]
    code = (run or _run)(command, target, on_line)
    if code != 0:
        last = next((line for line in reversed(tail) if line.strip()), "")
        raise RuntimeError(f"the client's installer failed ({code}): {last}".strip())
    (root / ".installed").write_text(LUMINE_REVISION, encoding="utf-8")
    say(INSTALLED, 1.0)
    return target


def _fetch(url: str, on_progress: Callable[[float], None]) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "aiko-game-body"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            total = int(response.headers.get("Content-Length") or 0)
            buffer = io.BytesIO()
            while chunk := response.read(256 * 1024):
                buffer.write(chunk)
                if buffer.tell() > MAX_ARCHIVE_BYTES:
                    raise RuntimeError("the download is far bigger than the client")
                if total:
                    on_progress(min(1.0, buffer.tell() / total))
            return buffer.getvalue()
    except OSError as e:
        raise RuntimeError(f"could not download the client from GitHub ({e})") from e


def _unpack_client(data: bytes, root: Path) -> None:
    """Unpack only `client/` from GitHub's archive (`Lumine2-<rev>/client/...`)."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise RuntimeError("the download is not a zip archive") from e
    found = False
    for info in archive.infolist():
        path = PurePosixPath(info.filename)
        if info.is_dir() or len(path.parts) < 3 or path.parts[1] != "client":
            continue
        if path.is_absolute() or ".." in path.parts or "\\" in info.filename:
            raise RuntimeError(f"{info.filename}: a path outside the client")
        out = root.joinpath(*path.parts[1:])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(archive.read(info))
        found = True
    if not found:
        raise RuntimeError("the archive has no client/ folder")


def _run(command: list[str], cwd: Path, on_line: Callable[[str], None]) -> int:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    process = subprocess.Popen(
        command,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=flags,
    )
    assert process.stdout is not None
    for line in process.stdout:
        on_line(line.rstrip())
    return process.wait()
