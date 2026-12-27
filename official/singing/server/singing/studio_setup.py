"""The studio: what `studio.py` needs, put into the plugin's own data folder.

The studio folder (`<data_dir>/studio/`, or on the disk the person chose:
`ctx.cache_dir("studio")`) holds a Python environment of its own (made with uv, so
its packages never meet Core's, and with that Python and uv's cache inside,
so removing the plugin leaves nothing elsewhere), the source of the singing model at one
commit, and the models. Every model is pinned by its SHA-256 and a download
cut off goes on from where it stopped. `ready.json` is written last; without
it the studio is not there.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import shutil
import sys
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
# Raised when an installed studio must be made again.
EDITION = 1
PYTHON = "3.11"
CREATE_NO_WINDOW = 0x08000000
IDLE_PRIORITY = 0x00000040
# What the finished studio takes at most, and the room it needs to be made.
NEEDS_BYTES = 14 * 1024**3
CUDA_INDEX = "https://download.pytorch.org/whl/cu126"

HUB = "https://huggingface.co"
# SoulX-Singer, Apache-2.0.
SOURCE_COMMIT = "81aeb3ae772c70093c3de74dc23c92d983801ae4"
SOURCE = f"https://codeload.github.com/Soul-AILab/SoulX-Singer/zip/{SOURCE_COMMIT}"
SOURCE_PARTS = (
    "LICENSE",
    "soulxsinger/",
    "preprocess/tools/f0_extraction.py",
    "preprocess/tools/vocal_separation/modules/",
)


class SetupError(Exception):
    """The studio could not be made; the message is a code the page has words for."""


@dataclass(frozen=True)
class Model:
    path: str
    url: str
    size: int
    sha256: str


_WHISPER = f"{HUB}/openai/whisper-base/resolve/e37978b90ca9030d5170a5c07aadb050351a65bb"
MODELS = (
    # The singing model, Apache-2.0.
    Model(
        "sing.pt",
        f"{HUB}/Soul-AILab/SoulX-Singer/resolve/ecbb8cd605dcd557e15637b3327230cd933dcad8/model-svc.pt",
        2793965154,
        "38e72d9e15be6eef3cc937daaf81421a7b5b546816786530bb9aa346cee5d43c",
    ),
    # Voices out of a mix, MIT.
    Model(
        "split.ckpt",
        f"{HUB}/KimberleyJSN/melbandroformer/resolve/ac9b0614ab3cd7f77219e18ba494dfd93956c348/MelBandRoformer.ckpt",
        913106900,
        "87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e",
    ),
    # The notes of a voice (RMVPE), from SoulX-Singer's own set.
    Model(
        "notes.pt",
        f"{HUB}/Soul-AILab/SoulX-Singer-Preprocess/resolve/83dc50289d22a81b1e9998f5b9e111aef7c1fdcd/rmvpe/rmvpe.pt",
        181184272,
        "6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193",
    ),
    # The words of a voice (Whisper base), Apache-2.0.
    Model(
        "openai/whisper-base/model.safetensors",
        f"{_WHISPER}/model.safetensors",
        290403936,
        "07cadb9f25677c8d50df603e66a98fbd842cce45047139baeb16e6219a1e807b",
    ),
    Model(
        "openai/whisper-base/config.json",
        f"{_WHISPER}/config.json",
        1983,
        "a153c53883a6799b6f056b4a8d1a515c9926d03994682ba88a7616618d7da0c1",
    ),
    Model(
        "openai/whisper-base/preprocessor_config.json",
        f"{_WHISPER}/preprocessor_config.json",
        184990,
        "9b5cd03a36fbb8a627c64d98a5b5b126ead95a77720723944487311f0110b666",
    ),
)
# The two steps the person sees.
PROGRAMS, SINGING = 1, 2
# How often the first step looks how far it is.
LOOK_S = 2.0

Moved = Callable[[int], None]  # the bytes that are there
Progress = Callable[[int, float], None]  # the step, and 0..1 of the whole work


def python_of(studio: Path) -> Path:
    if sys.platform == "win32":
        return studio / "venv" / "Scripts" / "python.exe"
    return studio / "venv" / "bin" / "python"


def ready(studio: Path) -> bool:
    try:
        made = json.loads((studio / "ready.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return made == {"edition": EDITION} and python_of(studio).is_file()


def uv_command() -> str | None:
    """uv as Core finds it: the desktop app's own, on PATH, or where its installer puts it."""
    if own := os.environ.get("AIKO_UV"):
        return own
    if found := shutil.which("uv"):
        return found
    local = Path.home() / ".local" / "bin" / ("uv.exe" if sys.platform == "win32" else "uv")
    return str(local) if local.is_file() else None


# What a child may know of Core's environment: where things are, never a key.
_ENV = (
    "PATH", "PATHEXT", "HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "PROGRAMDATA",
    "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "LANG",
    "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
    "SSL_CERT_FILE", "SSL_CERT_DIR",
)  # fmt: skip


def child_env(**more: str) -> dict[str, str]:
    known = {name: os.environ[name] for name in _ENV if name in os.environ}
    return {**known, "PYTHONUTF8": "1", **more}


async def run_quietly(argv: list[str], **options) -> asyncio.subprocess.Process:
    """Start a program at the lowest priority, with no window."""
    if sys.platform == "win32":
        options["creationflags"] = CREATE_NO_WINDOW | IDLE_PRIORITY
    elif nice := shutil.which("nice"):
        argv = [nice, "-n", "19", *argv]
    return await asyncio.create_subprocess_exec(*argv, stdin=asyncio.subprocess.DEVNULL, **options)


async def stop(process: asyncio.subprocess.Process) -> None:
    if process.returncode is None:
        with contextlib.suppress(ProcessLookupError):
            process.kill()
        await process.wait()


def has_card() -> bool:
    return shutil.which("nvidia-smi") is not None


def programs_size(video_card: bool, platform: str = sys.platform) -> int:
    """About what Python and the packages take on the disk, unpacked: PyTorch's CUDA is most of it."""
    if platform == "linux":
        return 6 * 1024**3
    return int((4.5 if platform == "win32" and video_card else 1) * 1024**3)


def requirements(video_card: bool, platform: str = sys.platform) -> str:
    """The pinned packages; on Windows PyPI's torch has no CUDA, so it comes from PyTorch's index."""
    text = (HERE / "requirements.txt").read_text(encoding="utf-8")
    if platform == "win32" and video_card:
        lines = [f"{x}+cu126" if x.startswith("torch==") else x for x in text.splitlines()]
        text = f"--extra-index-url {CUDA_INDEX}\n" + "\n".join(lines) + "\n"
    return text


def _size(folder: Path) -> int:
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file() and not p.is_symlink())


def _packed(studio: Path) -> Path:
    """Holds the list of packages once all of them are in; goes with the environment."""
    return studio / "venv" / "aiko-packages.txt"


def has_packages(studio: Path) -> bool:
    """Whether the first step is done, by a try before this one."""
    try:
        done = _packed(studio).read_text(encoding="utf-8")
    except OSError:
        return False
    return done == requirements(has_card()) and python_of(studio).is_file()


async def _packages(studio: Path, log: Path, moved: Moved) -> None:
    """Python and the packages; `moved` hears the bytes that are there.

    uv does not say how far one package is, and PyTorch alone is minutes. So
    the disk's free space tells: a file's own size is not up to date on Windows
    while it is written.
    """
    if has_packages(studio):
        await asyncio.to_thread(shutil.rmtree, studio / "cache", True)
        return
    uv = uv_command()
    if not uv:
        raise SetupError("no_uv")
    wanted = studio / "requirements.txt"
    wanted.write_text(requirements(has_card()), encoding="utf-8")
    steps = [
        [uv, "venv", "--clear", "--python", PYTHON, str(studio / "venv")],
        [
            uv, "pip", "install", "--python", str(python_of(studio)), "--only-binary", ":all:",
            "--index-strategy", "unsafe-best-match", "-r", str(wanted),
        ],
    ]  # fmt: skip
    env = child_env(
        UV_NO_PROGRESS="1",
        UV_CACHE_DIR=str(studio / "cache"),
        UV_PYTHON_INSTALL_DIR=str(studio / "python"),
        # Never the computer's own Python: the person may remove it.
        UV_PYTHON_PREFERENCE="only-managed",
    )
    # A failed try left some of it.
    most = left = await asyncio.to_thread(
        lambda: _size(studio / "cache") + _size(studio / "python")
    )
    free = shutil.disk_usage(studio).free
    moved(most)
    for argv in steps:
        with log.open("ab") as out:
            process = await run_quietly(argv, stdout=out, stderr=out, env=env)
            ended = asyncio.ensure_future(process.wait())
            try:
                while not (await asyncio.wait({ended}, timeout=LOOK_S))[0]:
                    most = max(most, left + free - shutil.disk_usage(studio).free)
                    moved(most)
                code = await ended
            finally:
                ended.cancel()
                await stop(process)
        if code != 0:
            raise SetupError("packages")
    _packed(studio).write_text(wanted.read_text(encoding="utf-8"), encoding="utf-8")
    # Several GB, of use only to go on after a failed try.
    await asyncio.to_thread(shutil.rmtree, studio / "cache", True)


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


async def fetch(client: httpx.AsyncClient, model: Model, to: Path, moved: Moved) -> None:
    """Download one model, checked; `moved` hears the bytes that are there."""
    if to.is_file() and to.stat().st_size == model.size:
        moved(model.size)
        return
    to.parent.mkdir(parents=True, exist_ok=True)
    part = to.with_name(f"{to.name}.part")
    have = part.stat().st_size if part.is_file() else 0
    if have > model.size:
        part.unlink()
        have = 0
    if have < model.size:
        headers = {"Range": f"bytes={have}-"} if have else {}
        async with client.stream("GET", model.url, headers=headers) as answer:
            answer.raise_for_status()
            if have and answer.status_code != 206:
                have = 0  # the server starts over
            with part.open("ab" if have else "wb") as out:
                async for piece in answer.aiter_bytes(1 << 20):
                    await asyncio.to_thread(out.write, piece)
                    have += len(piece)
                    moved(have)
    if have != model.size or await asyncio.to_thread(_sha256, part) != model.sha256:
        part.unlink(missing_ok=True)
        raise SetupError("download")
    part.replace(to)


def unpack_source(archive: Path, to: Path) -> None:
    """Only the parts the work needs, out of the repository's zip."""
    shutil.rmtree(to, ignore_errors=True)
    with zipfile.ZipFile(archive) as packed:
        for item in packed.infolist():
            # `SoulX-Singer-<commit>/soulxsinger/...`
            name = item.filename.partition("/")[2]
            if item.is_dir() or ".." in name.split("/") or not name.startswith(SOURCE_PARTS):
                continue
            target = to / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(packed.read(item))
    if not (to / "soulxsinger").is_dir():
        raise SetupError("download")


def downloaded(studio: Path) -> int:
    """The bytes a try before this one left: the models, and the packages when all are in."""
    packages = programs_size(has_card()) if has_packages(studio) else 0
    return _size(studio / "models") + packages


async def install(studio: Path, progress: Progress) -> None:
    """Make the studio; `progress` hears the step and 0..1 of the whole."""
    if ready(studio):
        return
    studio.mkdir(parents=True, exist_ok=True)
    (studio / "ready.json").unlink(missing_ok=True)
    models = studio / "models"
    if shutil.disk_usage(studio).free < NEEDS_BYTES - downloaded(studio):
        raise SetupError("no_space")
    programs, total = programs_size(has_card()), sum(m.size for m in MODELS)
    whole = programs + total

    def installed(size: int) -> None:
        # The size is an estimate: the last percent comes when uv has ended.
        progress(PROGRAMS, min(size, programs * 0.98) / whole)

    await _packages(studio, studio / "install.log", installed)
    # What a try before this one left counts at once, not after the source has come.
    there = await asyncio.to_thread(_size, models)
    progress(SINGING, min(1.0, (programs + there) / whole))
    before, most = programs, programs + there
    timeout = httpx.Timeout(30.0, read=120.0)
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=timeout) as client:
            answer = await client.get(SOURCE)
            answer.raise_for_status()
            archive = studio / "source.zip"
            await asyncio.to_thread(archive.write_bytes, answer.content)
            await asyncio.to_thread(unpack_source, archive, studio / "source")
            archive.unlink()
            for model in MODELS:

                def moved(size: int, start: int = before) -> None:
                    # What is there of the later models is counted already.
                    nonlocal most
                    most = max(most, start + size)
                    progress(SINGING, min(1.0, most / whole))

                await fetch(client, model, models / model.path, moved)
                before += model.size
    except httpx.HTTPError as e:
        raise SetupError("download") from e
    (studio / "ready.json").write_text(json.dumps({"edition": EDITION}), encoding="utf-8")


def remove(studio: Path) -> None:
    (studio / "ready.json").unlink(missing_ok=True)
    shutil.rmtree(studio, ignore_errors=True)
