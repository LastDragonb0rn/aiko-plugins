"""Tailscale: reach the home computer away from home (roadmap 6.3.22).

Aiko itself only tries every address the home computer has, so a phone that
is on the same private network as the home computer finds it anywhere (Core
case M374). This plugin sets that network up with Tailscale, a third-party
service (owner, 2026-12-24: kept out of Aiko itself, as an open plugin anyone
could write for another network):

- its page says Tailscale is someone else's service, links its terms and
  privacy policy, and the install waits for «I understand» (case TS1);
- a step-by-step guide ticks what is done (TS2);
- on the home computer it installs Tailscale (Windows: `winget`, which asks
  for the administrator's yes there) and signs it in (`tailscale up`, whose
  sign-in page the app opens), only from the app on that computer:
  `request["from"]["here"]` (SDK 1.27); a phone sees the state and the guide
  (TS3).

The person signs in with their own free account; Aiko never sees it.
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from aiko.sdk import PluginContext

PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")

DOWNLOAD = "https://tailscale.com/download"
WINGET = [
    "winget",
    "install",
    "--id",
    "Tailscale.Tailscale",
    "--exact",
    "--silent",
    "--accept-package-agreements",
    "--accept-source-agreements",
]
LOGIN_URL = re.compile(r"https://login\.tailscale\.com/\S+")
TIMEOUTS = {"install": 15 * 60.0, "login": 10 * 60.0}
KEEP_LINES = 40

# Where the command is when it is not on PATH (a service started before PATH had it).
PLACES = {
    "win32": [Path(r"C:\Program Files\Tailscale\tailscale.exe")],
    "darwin": [Path("/Applications/Tailscale.app/Contents/MacOS/Tailscale")],
}

TITLE = {
    "en": "Away from home",
    "uk": "Поза домом",
    "ru": "Вне дома",
    "es": "Fuera de casa",
    "ja": "外出先から",
}


class Job:
    """An install or a sign-in running now, with the lines it printed."""

    def __init__(self, action: str) -> None:
        self.action = action
        self.state = "running"
        self.problem: str | None = None
        self.started = time.monotonic()
        self.log: list[str] = []
        self.process: asyncio.subprocess.Process | None = None

    def finish(self, problem: str | None) -> None:
        self.state = "failed" if problem else "done"
        self.problem = problem

    def view(self) -> dict[str, Any]:
        url = next(
            (m.group(0) for line in self.log if (m := LOGIN_URL.search(line))), None
        )
        return {
            "action": self.action,
            "state": self.state,
            "problem": self.problem,
            "elapsed_secs": int(time.monotonic() - self.started),
            "log_tail": self.log[-5:],
            "login_url": url,
        }


_job: dict[str, Job] = {}
_tasks: set[asyncio.Task] = set()


def find() -> str | None:
    """The tailscale command on this PC, or None when it is not installed."""
    if found := shutil.which("tailscale"):
        return found
    return next((str(p) for p in PLACES.get(sys.platform, []) if p.is_file()), None)


def parse_status(raw: str) -> dict[str, Any]:
    """`tailscale status --json` as the page shows it."""
    data = json.loads(raw)
    me = data.get("Self") or {}
    state = data.get("BackendState") or ""
    return {
        "running": state == "Running",
        "needs_login": state in ("NeedsLogin", "NoState"),
        "name": (me.get("DNSName") or "").rstrip(".") or None,
        "addresses": list(me.get("TailscaleIPs") or []),
    }


def _hidden() -> dict[str, Any]:
    return (
        {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    )  # CREATE_NO_WINDOW


async def status() -> dict[str, Any]:
    """Whether Tailscale is installed, signed in and on, with this PC's name."""
    command = find()
    found: dict[str, Any] = {
        "installed": command is not None,
        "running": False,
        "needs_login": False,
        "name": None,
        "addresses": [],
    }
    if command:
        try:
            process = await asyncio.create_subprocess_exec(
                command,
                "status",
                "--json",
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                **_hidden(),
            )
            out, _ = await asyncio.wait_for(process.communicate(), 5)
            found.update(parse_status(out.decode("utf-8", "replace")))
        except (OSError, TimeoutError, ValueError):
            pass
    return found


def can_install() -> bool:
    """Whether this PC installs Tailscale by itself (Windows with winget)."""
    return sys.platform == "win32" and shutil.which("winget") is not None


def start(action: str) -> Job:
    """Start installing or signing in; the running job if there is one."""
    current = _job.get("job")
    if current and current.state == "running":
        return current
    job = Job("install" if action == "install" else "login")
    _job["job"] = job
    task = asyncio.get_running_loop().create_task(_run(job))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return job


async def _read(job: Job) -> None:
    assert job.process and job.process.stdout
    async for raw in job.process.stdout:
        line = raw.decode("utf-8", "replace").strip()
        if line:
            job.log = (job.log + [line])[-KEEP_LINES:]


async def _run(job: Job) -> None:
    if job.action == "install":
        argv = WINGET
    else:
        command = find()
        if not command:
            job.finish("Tailscale is not installed yet: install it first")
            return
        argv = [command, "up"]
    try:
        job.process = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            **_hidden(),
        )
    except OSError as e:
        job.finish(f"could not run {argv[0]}: {e}")
        return
    try:
        await asyncio.wait_for(_read(job), TIMEOUTS[job.action])
        code = await job.process.wait()
    except TimeoutError:
        job.process.kill()
        job.finish(f"gave up after {TIMEOUTS[job.action] / 60:.0f} minutes")
        return
    job.finish(
        None if code == 0 else f"exited with code {code}: {' '.join(job.log[-2:])}"
    )


async def call(request: dict) -> dict:
    """What the page asks: `state`, `install` or `login`."""
    op = request.get("op", "state")
    here = bool((request.get("from") or {}).get("here"))
    if op in ("install", "login"):
        if not here:
            # A change to the home computer is made only at the home computer.
            return {"problem": "home-only"}
        if op == "install" and not can_install():
            return {"download": DOWNLOAD}
        start(op)
    job = _job.get("job")
    return {
        **await status(),
        "here": here,
        "can_install": can_install(),
        "download": DOWNLOAD,
        "job": job.view() if job else None,
    }


def register(ctx: PluginContext) -> None:
    ctx.add_app("away", TITLE, PAGE, call)


def _reset_for_tests() -> None:
    _job.clear()
