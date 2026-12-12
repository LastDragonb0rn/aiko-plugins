"""Runs the Lumine 2 client on the gaming PC when the plugin's server part asks.

Lumine 2 (https://github.com/LumineResearch/Lumine2) plays a game the way a
person does: it looks at the screen five times a second and presses keys and
moves the mouse. Its client is a Windows program of its own, downloaded and
installed by `install.py` into the plugin's data folder; this module only
starts it, reads its log, and stops it. Nothing of Lumine is copied here.

The plugin's device part owns one runner. The server part says `play` with a
game, a task and the server's address; the runner starts the client with
exactly those, and reports back what it does:

- `started` once the client is running;
- `thought` for each thought the model writes before it acts (Lumine 2 thinks
  when the situation changes, and at least every 24 seconds);
- `stopped` when the client ends, with the last lines it printed when it
  ended on its own (no window for the game, the server unreachable).

Stopping presses Ctrl+F12, the client's own stop key, so it releases what it
holds and ends cleanly; only a client that does not end in a few seconds is
killed, and then every key it might have held is let go here.

Standard library only: the screen agent runs with a few pinned packages, and
a device part may add none.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# How long the client gets to stop by itself after Ctrl+F12.
STOP_GRACE_S = 6.0

# Seconds the client waits before it takes the keyboard: time for the game
# window to come to the front.
START_DELAY_S = 3

# Lines of the client's own output kept, to say why it ended.
TAIL_LINES = 12

# Keys a killed client may have left held down (Windows virtual-key codes):
# movement, the modifiers, space, and the mouse buttons are handled apart.
HELD_KEYS = {
    "W": 0x57,
    "A": 0x41,
    "S": 0x53,
    "D": 0x44,
    "Shift": 0x10,
    "Ctrl": 0x11,
    "Alt": 0x12,
    "Space": 0x20,
    "E": 0x45,
    "F": 0x46,
    "Q": 0x51,
    "R": 0x52,
}


@dataclass(frozen=True)
class Game:
    """A game the client has a prompt for (`prompts/games/<key>.txt`)."""

    key: str
    process: str = ""
    task: str = ""

    def as_dict(self) -> dict[str, str]:
        """How the hub hears about it."""
        return {"key": self.key, "process": self.process, "task": self.task}


@dataclass
class _Run:
    game: Game
    task: str
    process: subprocess.Popen
    log_path: Path
    out_path: Path
    started_at: float
    offset: int = 0
    tail: deque = field(default_factory=lambda: deque(maxlen=TAIL_LINES))
    stopping: bool = False


class LumineRunner:
    """Starts, watches and stops the Lumine 2 client on this PC."""

    def __init__(self, client_dir: Path | str, *, monitor: int = 1, clock=time.time):
        """Point it at the client.

        Args:
            client_dir: The `client/` folder of a Lumine 2 download, after its
                `install.ps1` has made `.venv` there.
            monitor: The display the game is on, numbered from 1.
            clock: Injectable for tests.
        """
        self.client_dir = Path(client_dir).expanduser()
        self.monitor = monitor
        self._clock = clock
        self._run: _Run | None = None

    # ---- what there is ---------------------------------------------------------

    @property
    def python(self) -> Path:
        """The client's own Python, from its installer."""
        windows = self.client_dir / ".venv" / "Scripts" / "python.exe"
        posix = self.client_dir / ".venv" / "bin" / "python"
        return windows if sys.platform == "win32" or windows.exists() else posix

    def problem(self) -> str:
        """Why the client cannot run here, or an empty string when it can."""
        if not (self.client_dir / "run.py").is_file():
            return f"no Lumine 2 client in {self.client_dir} (run.py is missing)"
        if not self.python.is_file():
            return "the Lumine 2 client is not installed yet"
        return ""

    def games(self) -> list[Game]:
        """The games the client has prompts for, with what its config.json says of them."""
        prompts = self.client_dir / "prompts" / "games"
        try:
            keys = sorted(path.stem for path in prompts.glob("*.txt"))
        except OSError:
            return []
        try:
            config = json.loads((self.client_dir / "config.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            config = {}
        settings = config.get("games") or {}
        default_task = str(config.get("default_instruction") or "")
        games = []
        for key in keys:
            entry = settings.get(key) or {}
            games.append(
                Game(
                    key=key,
                    process=str(entry.get("process_name") or ""),
                    task=str(entry.get("instruction") or default_task),
                )
            )
        return games

    def find(self, name: str) -> Game | None:
        """The game a name means: its exact key, else the one whose key contains it.

        English prompts (`_en`) win over the others, since the hub asks for
        English thoughts.
        """
        wanted = name.strip().lower().replace(" ", "_")
        games = self.games()
        for game in games:
            if game.key.lower() == wanted:
                return game
        matches = [game for game in games if wanted and wanted in game.key.lower()]
        matches.sort(key=lambda game: (not game.key.lower().endswith("_en"), game.key))
        return matches[0] if matches else None

    @property
    def playing(self) -> Game | None:
        """The game being played, while the client runs."""
        run = self._run
        return run.game if run is not None and run.process.poll() is None else None

    # ---- starting and stopping --------------------------------------------------

    def start(self, game_name: str, task: str, server_url: str) -> dict[str, Any]:
        """Start the client on a game. Any earlier run is stopped first.

        Args:
            game_name: A game's key, or part of it ("cyberpunk").
            task: What to do, in the prompt's language; empty keeps the game's own.
            server_url: The Lumine 2 server, as this PC reaches it.

        Returns:
            The `started` report, or an `error` one.
        """
        problem = self.problem()
        if problem:
            return {"event": "error", "error": problem}
        game = self.find(game_name)
        if game is None:
            known = ", ".join(g.key for g in self.games()) or "none"
            return {"event": "error", "error": f"no prompt for '{game_name}' (known: {known})"}
        if not server_url.strip():
            return {"event": "error", "error": "no Lumine 2 server address"}
        if self._run is not None:
            self.stop()

        logs = self.client_dir / "execution_data"
        logs.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        log_path = logs / f"aiko_{game.key}_{stamp}.jsonl"
        out_path = logs / f"aiko_{game.key}_{stamp}.out.txt"
        command = [
            str(self.python),
            "run.py",
            "--game",
            game.key,
            "--start-delay",
            str(START_DELAY_S),
            "--max-steps",
            "0",
            "--monitor-index",
            str(self.monitor),
            "--execution-data-path",
            str(log_path),
        ]
        if task.strip():
            command += ["--instruction", task.strip()]
        env = dict(os.environ)
        env.pop("MODEL_API_URL", None)  # it would override the address below
        env["MODEL_BASE_URL"] = server_url.strip().rstrip("/")
        env["PYTHONUNBUFFERED"] = "1"
        creation = 0
        if sys.platform == "win32":
            creation = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
        out = out_path.open("w", encoding="utf-8", errors="replace")
        try:
            process = subprocess.Popen(
                command,
                cwd=self.client_dir,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                creationflags=creation,
            )
        except OSError as e:
            out.close()
            return {"event": "error", "error": f"could not start the client ({e})"}
        out.close()
        self._run = _Run(
            game=game,
            task=task.strip() or game.task,
            process=process,
            log_path=log_path,
            out_path=out_path,
            started_at=self._clock(),
        )
        return {"event": "started", "game": game.key, "task": self._run.task}

    def stop(self) -> dict[str, Any] | None:
        """Stop the client: its own stop key first, then the hard way.

        Returns:
            The `stopped` report, or None when nothing was running.
        """
        run = self._run
        if run is None:
            return None
        run.stopping = True
        if run.process.poll() is None:
            press_stop_key()
            try:
                run.process.wait(STOP_GRACE_S)
            except subprocess.TimeoutExpired:
                run.process.kill()
                try:
                    run.process.wait(5)
                except subprocess.TimeoutExpired:
                    pass
                release_keys()
        return self._finish(run, asked=True)

    def _finish(self, run: _Run, *, asked: bool) -> dict[str, Any]:
        self._run = None
        code = run.process.poll()
        report: dict[str, Any] = {
            "event": "stopped",
            "game": run.game.key,
            "asked": asked,
            "code": code,
            "seconds": round(self._clock() - run.started_at, 1),
        }
        if not asked:
            report["output"] = _last_lines(run.out_path)
        return report

    # ---- what it is doing --------------------------------------------------------

    def poll(self) -> list[dict[str, Any]]:
        """New reports since the last call: thoughts, and the end of a run.

        Called by the agent every half second or so; reads only what the
        client appended to its log since the last call.
        """
        run = self._run
        if run is None:
            return []
        reports = [
            {"event": "thought", "game": run.game.key, "text": thought}
            for thought in self._new_thoughts(run)
        ]
        if run.process.poll() is not None and not run.stopping:
            reports.append(self._finish(run, asked=False))
        return reports

    def _new_thoughts(self, run: _Run) -> list[str]:
        try:
            with run.log_path.open("rb") as f:
                f.seek(run.offset)
                data = f.read()
        except OSError:
            return []
        # Only whole lines: the client may be halfway through one.
        end = data.rfind(b"\n") + 1
        run.offset += end
        thoughts = []
        for line in data[:end].splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                continue
            thought = str(record.get("thought") or "").strip()
            if thought:
                thoughts.append(thought)
        return thoughts


def _last_lines(path: Path) -> str:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(line for line in lines[-TAIL_LINES:] if line.strip())


# ---- the keyboard (Windows) -------------------------------------------------------

KEYEVENTF_KEYUP = 0x0002
VK_CONTROL = 0x11
VK_F12 = 0x7B


def press_stop_key() -> None:
    """Press Ctrl+F12, which the client watches for, from anywhere."""
    if sys.platform != "win32":
        return
    import ctypes

    user32 = ctypes.windll.user32
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(VK_F12, 0, 0, 0)
    time.sleep(0.15)  # the client looks every 10 ms
    user32.keybd_event(VK_F12, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)


def release_keys() -> None:
    """Let go of every key and mouse button a killed client may have held."""
    if sys.platform != "win32":
        return
    import ctypes

    user32 = ctypes.windll.user32
    for code in HELD_KEYS.values():
        user32.keybd_event(code, 0, KEYEVENTF_KEYUP, 0)
    # MOUSEEVENTF_LEFTUP, RIGHTUP, MIDDLEUP
    for flag in (0x0004, 0x0010, 0x0040):
        user32.mouse_event(flag, 0, 0, 0, 0)
