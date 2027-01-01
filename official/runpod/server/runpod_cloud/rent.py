"""The request that rents the computer, and the script it starts with.

No image of Aiko's own: a small public one with Python and uv in it
(`astral-sh/uv`), the open server from `pod/` sent in the start command, its
packages from PyPI at pinned versions, the models from their authors' pages on
Hugging Face. Nothing of Aiko's own code goes there, and nothing about the
person: only the voices, when a cloning model speaks in them, and those go to
this computer alone, over HTTPS, with a key made for this one run.
"""

from __future__ import annotations

import base64
import gzip
from pathlib import Path
from typing import Any

from .models import packages

IMAGE = "ghcr.io/astral-sh/uv:0.11.32-python3.13-trixie-slim"
PORT = 8000
NAME = "aiko-speech"
DISK_GB = 40
# Nobody asked for this long: Core is gone, so the computer ends itself. Also
# the longest a start may take, since the server asks for nothing before it.
GRACE_S = 25 * 60
POD = Path(__file__).parent / "pod"

# When a step fails there is no server yet: this says so on the same address,
# so the plugin gives the computer back at once instead of waiting.
FAILED = """\
import http.server, json, sys
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers()
        self.wfile.write(json.dumps({"ready": False, "error": sys.argv[1]}).encode())
http.server.HTTPServer(("0.0.0.0", 8000), H).serve_forever()
"""


def packed(text: str) -> str:
    return base64.b64encode(gzip.compress(text.encode(), 9, mtime=0)).decode()


def start_script(hearing: str, voice: str, defaults: dict[str, Any]) -> str:
    """The computer's start command, for `sh -c`."""
    pins = "\n".join(
        sorted(
            {
                line.strip()
                for name in packages(hearing, voice)
                for line in (POD / f"{name}.txt").read_text("utf-8").splitlines()
                if line.strip()
            }
        )
    )
    files = {
        "watchdog.py": str(defaults["watchdog"]),
        "failed.py": FAILED,
        "server.py": (POD / "server.py").read_text("utf-8"),
        "pins.txt": pins,
    }
    lines = [
        "mkdir -p /srv/speech && cd /srv/speech",
        'touch "$AIKO_HEARTBEAT"',
        *(f"echo {packed(text)} | base64 -d | gunzip > {n}" for n, text in files.items()),
        "python3 watchdog.py &",
        'fail() { echo "FAILED: $1"; exec python3 failed.py "$1"; }',
        "uv venv -q --clear env || fail venv",
        "uv pip install -q --no-deps --python env/bin/python -r pins.txt || fail packages",
        # Whisper's engine looks for the card's libraries on this path only.
        "export LD_LIBRARY_PATH=$(ls -d env/lib/python3*/site-packages/nvidia/*/lib"
        ' 2>/dev/null | sed "s|^|$PWD/|" | paste -sd:)',
        "env/bin/python server.py || fail server",
    ]
    return "\n".join(lines) + "\n"


def body(
    hearing: str, voice: str, key: str, gpu: str, hours: float, defaults: dict[str, Any]
) -> dict[str, Any]:
    """Runpod's create request."""
    env = {
        "HEARING": hearing,
        "VOICE": voice,
        "SPEECH_KEY": key,
        "AIKO_HEARTBEAT": str(defaults["heartbeat"]),
        "AIKO_GRACE": str(GRACE_S),
        "AIKO_LIMIT": str(int(hours * 3600)),
    }
    if defaults.get("folder"):
        # The person's own volume keeps the models between runs.
        env["HF_HOME"] = f"{defaults['folder']}/models"
    made: dict[str, Any] = {
        "name": NAME,
        "image": IMAGE,
        "cmd": ["sh", "-c", start_script(hearing, voice, defaults)],
        "gpu": {"id": gpu, "count": 1, "minCudaVersion": "12.8"},
        "cloud": defaults["cloud"],
        "disk": DISK_GB,
        "ports": [f"{PORT}/http"],
        "env": env,
    }
    if defaults.get("mounts"):
        made["mounts"] = defaults["mounts"]
    return made
