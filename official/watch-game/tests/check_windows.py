"""The part on the gaming PC against the real thing: Windows, OBS, and a made-up game.

Not run by pytest: it shows windows for about a minute and a half. On Windows,
with nothing else going on, from this folder::

    set PYTHONPATH=<aiko>\\server
    uv run --no-project --with pillow --with numpy --with websockets python check_windows.py ^
        --game D:\\aiko-obs-test\\test_game.exe --zip D:\\aiko-obs-test\\OBS.zip ^
        --sha256 <its digest> --work D:\\aiko-obs-test\\plugin

`test_game.exe` is `testcases/e2e/watch_game/test_game.cpp` of the aisuka
repository. It says PASS or FAIL for every line and saves the pictures it took.
"""

from __future__ import annotations

import argparse
import asyncio
import io
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "device"))

import watch_game_device as part
from watch_game_device import obs

COVER = """
import tkinter as tk
w = tk.Tk(); w.title("A private chat"); w.geometry("900x600+40+40")
w.configure(bg="#ff00ff"); w.attributes("-topmost", True); w.after(6000, w.destroy); w.mainloop()
"""
failed: list[str] = []


def outside() -> list[str]:
    """What OBS may leave on the PC outside its folder that goes into games."""
    import winreg

    found = (
        [r"C:\ProgramData\obs-studio-hook"]
        if Path(r"C:\ProgramData\obs-studio-hook").exists()
        else []
    )
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, r"Software\Khronos\Vulkan\ImplicitLayers") as key:
                names = [
                    winreg.EnumValue(key, n)[0]
                    for n in range(winreg.QueryInfoKey(key)[1])
                ]
        except OSError:
            continue
        found += [name for name in names if "obs" in name.lower()]
    return found


def ports(pid: int) -> list[str]:
    """The ports this program listens on."""
    told = subprocess.run(
        ["netstat", "-ano"], capture_output=True, text=True, check=False
    ).stdout
    rows = [line.split() for line in told.splitlines()]
    return [
        r[1]
        for r in rows
        if len(r) >= 4
        and r[-1] == str(pid)
        and r[0] in ("TCP", "UDP")
        and (r[0] == "UDP" or r[2].endswith(":0"))
    ]


def check(name: str, ok: bool, more: object = "") -> None:
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {more}", flush=True)
    if not ok:
        failed.append(name)


class Ctx:
    """What the agent gives the part, printed instead of sent."""

    def __init__(self, data: Path):
        self.data_dir = data
        self.log = SimpleNamespace(info=print, warning=print, exception=print)
        self.sent: list[dict] = []

    def add_picture_source(self, _id, _name, _read):
        async def nothing() -> None:
            pass

        return SimpleNamespace(show=nothing, hide=nothing)

    async def send(self, message: dict) -> None:
        self.sent.append(message)


async def until(true, seconds: float) -> bool:
    ends = time.monotonic() + seconds
    while time.monotonic() < ends:
        if true():
            return True
        await asyncio.sleep(0.05)
    return False


def purple(jpeg: bytes) -> float:
    """How much of the picture is the window laid over the game."""
    image = Image.open(io.BytesIO(jpeg)).convert("RGB").resize((96, 54))
    seen = [r > 200 and g < 80 and b > 200 for r, g, b in image.getdata()]
    return sum(seen) / len(seen)


async def look(watch, tries: int = 40) -> bytes | None:
    for _ in range(tries):
        try:
            return await watch.picture(1920)
        except part.NoPicture as e:
            why = e
            await asyncio.sleep(0.1)
    print("      no picture:", why)
    return None


async def main() -> int:
    parser = argparse.ArgumentParser()
    for name in ("--game", "--zip", "--work"):
        parser.add_argument(name, type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)

    before = outside()
    began = time.monotonic()
    await asyncio.to_thread(
        obs.install,
        args.work,
        lambda *_: None,
        url=args.zip.as_uri(),
        sha256=args.sha256,
    )
    check("installed", obs.installed(args.work), f"{time.monotonic() - began:.1f} s")

    ctx = Ctx(args.work)
    watch = part.Watch(ctx)
    began = time.monotonic()
    await watch.watch()
    started = await until(lambda: watch.step in ("waiting", "watching", "problem"), 60)
    check(
        "OBS starts",
        started and watch.step != "problem",
        f"{time.monotonic() - began:.1f} s",
    )
    if watch.obs is not None and watch.obs.running:
        listens = ports(watch.obs._process.pid)
        check("OBS listens on no port", not listens, listens)
    new = [name for name in outside() if name not in before]
    check("nothing of it goes into games", not new, new)
    try:
        for mode in ("window", "borderless", "fullscreen"):
            # The folder makes it a game in a window too, as an installed one is.
            watch.games = [
                {"name": "Aiko test game", "folder": str(args.game.resolve().parent)}
            ]
            game = subprocess.Popen(
                [str(args.game), "--mode", mode, "--load", "20", "--seconds", "20"],
                cwd=args.work,
            )
            try:
                began = time.monotonic()
                found = await until(lambda: watch.step == "watching", 15)
                check(
                    f"{mode}: found",
                    found,
                    f"{time.monotonic() - began:.1f} s {watch.game}",
                )
                jpeg = await look(watch) if found else None
                way = "its screen" if watch._by_screen else "its window"
                check(
                    f"{mode}: picture",
                    jpeg is not None,
                    f"{len(jpeg or b'')} bytes, {way}",
                )
                if jpeg:
                    (args.work / f"plugin-{mode}.jpg").write_bytes(jpeg)
                    await asyncio.sleep(0.5)
                    check(f"{mode}: it moves", await look(watch) != jpeg)
                if mode == "window" and jpeg:
                    cover = subprocess.Popen([sys.executable, "-c", COVER])
                    await asyncio.sleep(3)
                    under = await look(watch, 5)
                    share = purple(under) if under else 0.0
                    check(
                        "a window over the game is not seen",
                        share < 0.02,
                        f"{share:.0%}",
                    )
                    if under:
                        (args.work / "plugin-covered.jpg").write_bytes(under)
                    cover.wait(15)
                    watch.obs._process.kill()
                    await until(lambda: watch.step == "starting", 10)
                    back = await until(
                        lambda: watch.step in ("waiting", "watching"), 40
                    )
                    check("OBS killed and back", back, watch.step)
            finally:
                game.kill()
                game.wait()
            gone = await until(lambda: watch.step == "waiting", 10)
            check(f"{mode}: closed, waits for the next", gone, watch.step)
        process = watch.obs._process if watch.obs else None
    finally:
        await watch.stop()
    check("OBS closed", process is not None and process.poll() is not None)
    print("FAILED: " + ", ".join(failed) if failed else "ALL PASS")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
