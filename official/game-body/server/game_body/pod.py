"""The game pod: a RunPod GPU that serves Lumine 2 while she plays.

Lumine 2 needs about 14 GB of a recent card (RTX 40/50 series, H100) beside
nothing else. So, unless the plugin's `server_url` names a server of your
own, it rents one on the person's RunPod account (`ctx.gpu`) the moment she is
asked to play, and ends it `pod_idle_minutes` after she stops. It is a pod of its own, not a
part of the voice pod: it lives only while she plays, needs a different GPU
and a different CUDA, and must not take her voice down with it.

What makes the second start quick is the volume (`LAUNCH_GLOBAL_VOLUME`, the
same one the voice pod uses), in this plugin's own folder there
(`ctx.gpu.defaults["folder"]`):

- `models/<repo>/`: the weights, downloaded once (some 20 GB);
- `env-<key>.tar`: the server's Python environment and compiled kernels,
  packed after the first install and unpacked onto the pod's own disk on
  every later start. Its key is the Lumine 2 revision and the GPU's
  architecture, so a different card or a newer Lumine builds afresh.

The first start installs everything (CUDA extensions, PyTorch) and takes the
better part of half an hour; later ones take minutes, most of it the image.

The pod ends itself too: Core's own pod watchdog runs in it
(`ctx.gpu.defaults["watchdog"]`), so a Core that died mid-game does not leave
it billing. The plugin keeps its heartbeat fresh while she plays.

Nothing here has run against a real pod yet (see the plugin's README).
"""

from __future__ import annotations

import base64
import json
import secrets
import shlex
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import httpx
from loguru import logger

# The Lumine 2 code the pod runs, pinned: its server and its weights move
# together, and an untested revision is not what a game should start on.
LUMINE_REPO = "https://github.com/LumineResearch/Lumine2"
LUMINE_REVISION = "8deaf30de56ff88fa0e8e9b1e6f337991aeb3d43"

# Ubuntu 24.04 with the CUDA 13.0 toolkit, which Lumine's installer builds
# its kernels with; the driver comes from the host.
IMAGE = "nvidia/cuda:13.0.3-devel-ubuntu24.04"

PORT = 8000
NAME = "aiko-body"
CODE_DIR = "/root/lumine2"
POD_LOG = "/tmp/body.log"
# The line a failed start leaves in the pod's log.
FAILED = "body: FAILED"

# How long the first start may take: the image, 20 GB of weights, and a
# build of CUDA extensions on a fresh volume.
FIRST_START_S = 50 * 60
# A start with everything on the volume already.
LATER_START_S = 15 * 60
POLL_S = 10.0

# The pod's own disk: the unpacked environment (about 10 GB) and room to
# build it.
DISK_GB = 60


@dataclass
class PodState:
    """The game pod this Core rented, kept in the plugin's data folder."""

    pod_id: str = ""
    url: str = ""
    gpu: str = ""
    started_at: float = 0.0


def load_state(path: Path) -> PodState:
    """The pod remembered from earlier, or an empty state."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return PodState(**{k: data[k] for k in asdict(PodState()) if k in data})
    except (OSError, ValueError, TypeError):
        return PodState()


def save_state(path: Path, state: PodState) -> None:
    """Remember the pod, so a restarted Core finds it again rather than renting another."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(state)), encoding="utf-8")


def start_script(model: str, defaults: dict[str, Any]) -> str:
    """The pod's start command: fetch, install or unpack, then serve.

    Every step that a later pod can reuse leaves its result on the volume.
    Without a volume the pod still works, it just installs every time.
    """
    store = defaults.get("folder") or "/root/lumine2-store"
    model = model.strip()
    model_dir = f"{store}/models/{model.replace('/', '--')}"
    server = f"{CODE_DIR}/server"
    watchdog = base64.b64encode(str(defaults["watchdog"]).encode()).decode()
    heartbeat = str(defaults["heartbeat"])
    q = shlex.quote
    lines = [
        "set -u",
        f"exec > >(tee -a {POD_LOG}) 2>&1",
        # A failed step leaves the pod up and says so: the hub reads this
        # line and ends the pod, rather than waiting out its timeout while
        # Runpod restarts the container into the same failure.
        f'fail() {{ echo "{FAILED}: $*"; sleep infinity; }}',
        f"touch {heartbeat}",
        "export DEBIAN_FRONTEND=noninteractive",
        "apt-get update -qq && apt-get install -y -qq git curl ca-certificates python3 >/dev/null",
        f"echo {watchdog} | base64 -d > /tmp/watchdog.py",
        "python3 /tmp/watchdog.py &",
        f"mkdir -p {q(store)}/models",
        # The code, at the pinned revision.
        f"git clone -q {LUMINE_REPO} {CODE_DIR} || fail 'could not fetch Lumine 2'",
        f"git -C {CODE_DIR} checkout -q {LUMINE_REVISION} || fail 'no revision {LUMINE_REVISION}'",
        # uv, for the weights now and for the installer later.
        "curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh",
        'export PATH="$HOME/.local/bin:$PATH"',
        # The weights: once onto the volume, then read from there.
        f"if [ ! -f {q(model_dir)}/.complete ]; then",
        f"  echo 'body: downloading {model}'",
        f"  uvx --from 'huggingface_hub[hf_transfer]' hf download {q(model)} --local-dir {q(model_dir)}"
        f" && touch {q(model_dir)}/.complete || fail 'could not download the weights'",
        "fi",
        # The environment: unpacked if this GPU's was packed before, else
        # installed and then packed for next time.
        "ARCH=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -n1 | tr -d '. ')",
        f"ENV_TAR={q(store)}/env-{LUMINE_REVISION[:12]}-sm$ARCH.tar",
        'if [ -f "$ENV_TAR" ]; then',
        "  echo 'body: unpacking the environment from the volume'",
        f'  tar -xf "$ENV_TAR" --no-same-owner -C {server} || fail "could not unpack $ENV_TAR"',
        "else",
        "  echo 'body: installing (the first time takes a while)'",
        f"  (cd {server} && bash install.sh --model-path {q(model_dir)}) || fail 'install.sh failed'",
        # Download caches stay out: only what a start needs is kept.
        f'  tar -cf "$ENV_TAR.part" -C {server} --exclude=.install-cache/uv-cache'
        " --exclude=.install-cache/pip --exclude=.install-cache/tmp .venv .install-cache"
        ' && mv "$ENV_TAR.part" "$ENV_TAR"',
        "fi",
        # Its saved settings name the model where this pod sees it.
        f"export MODEL_PATH={q(model_dir)}",
        f"cd {server} && SERVER_HOST=0.0.0.0 PORT={PORT} exec bash start.sh --idle-reset-secs 600",
    ]
    # `exec > >(...)` is bash.
    script = "\n".join(lines) + "\n"
    return f"bash -c {q(script)}"


def pod_body(config: Any, defaults: dict[str, Any], gpu: str) -> dict[str, Any]:
    """The RunPod create request for the game pod."""
    body: dict[str, Any] = {
        "name": NAME,
        "image": IMAGE,
        "cmd": ["sh", "-c", start_script(config.model, defaults)],
        "gpu": {"id": gpu, "count": 1, "minCudaVersion": "13.0"},
        "cloud": defaults["cloud"],
        "disk": DISK_GB,
        "ports": [f"{PORT}/http"],
        "env": {
            "HF_HUB_ENABLE_HF_TRANSFER": "1",
            "AIKO_HEARTBEAT": str(defaults["heartbeat"]),
            # Quiet for longer than her idle time after a game: Core has
            # gone, nobody will end it.
            "AIKO_GRACE": str(int(config.pod_idle_minutes * 60 + 600)),
            "AIKO_LIMIT": str(int(float(defaults["max_hours"]) * 3600 + 900)),
            # Keeps the pod's own kill switch unique to it.
            "AIKO_BODY_NONCE": secrets.token_hex(4),
        },
    }
    if defaults.get("mounts"):
        body["mounts"] = defaults["mounts"]
    return body


def gpus(config: Any) -> list[str]:
    """The GPU types to try, in order."""
    return [g.strip() for g in config.pod_gpus.split(",") if g.strip()]


def healthy(url: str, *, client: httpx.Client | None = None) -> bool:
    """Whether the Lumine 2 server answers its health check."""
    try:
        if client is not None:
            r = client.get(f"{url}/health", timeout=10)
        else:
            r = httpx.get(f"{url}/health", timeout=10)
    except httpx.HTTPError:
        return False
    return r.status_code == 200


class GamePod:
    """Rents, finds again, keeps alive and ends the game pod."""

    def __init__(
        self,
        gpu: Any,
        state_path: Path,
        *,
        health: Callable[[str], bool] = healthy,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ):
        """Set up.

        Args:
            gpu: The plugin's `ctx.gpu` (`aiko.sdk.GpuPods`).
            state_path: Where the rented pod is remembered.
            health: Whether a Lumine 2 server answers; injectable.
            clock: Injectable.
            sleep: Injectable.
        """
        self._gpu = gpu
        self._path = state_path
        self._health = health
        self._clock = clock
        self._sleep = sleep
        self.state = load_state(state_path)

    @property
    def available(self) -> bool:
        """Whether a pod can be rented at all (a RunPod key is set in Core)."""
        return self._gpu.available

    @property
    def url(self) -> str:
        """The server's address while a pod is up, else empty."""
        return self.state.url

    def ensure(self, config: Any, say: Callable[[str], None] = logger.info) -> str:
        """The server's address: the pod already up, or a new one. Blocking.

        Args:
            config: The plugin's settings.
            say: Where to report progress.

        Returns:
            The base URL of the Lumine 2 server.

        Raises:
            RuntimeError: No GPU was free, or the server never came up.
        """
        if not self._gpu.available:
            raise RuntimeError("no RunPod key is set in Core, and no server_url either")
        state = self.state
        if state.pod_id:
            try:
                pod = self._gpu.get(state.pod_id)
            except Exception:
                pod = {}
            if pod and str(pod.get("desiredStatus", "")).upper() == "RUNNING":
                if self._health(state.url):
                    return state.url
                say("The game pod is up but its server is still starting.")
                return self._wait(state.url, LATER_START_S, say)
            self._forget()

        defaults = self._gpu.defaults
        failures = []
        for gpu in gpus(config):
            try:
                pod = self._gpu.create(pod_body(config, defaults, gpu))
            except RuntimeError as e:
                failures.append(f"{gpu}: {e}")
                say(f"{gpu} is not available, trying the next one.")
                continue
            pod_id = str(pod.get("id") or "")
            url = self._gpu.proxy_url(pod_id, PORT)
            self.state = PodState(pod_id=pod_id, url=url, gpu=gpu, started_at=self._clock())
            save_state(self._path, self.state)
            say(f"Game pod {pod_id} on {gpu}; waiting for Lumine 2 to come up.")
            try:
                return self._wait(url, FIRST_START_S, say)
            except RuntimeError:
                self.stop("never came up")
                raise
        raise RuntimeError("No GPU for the game pod was available:\n" + "\n".join(failures))

    def _wait(self, url: str, timeout_s: float, say: Callable[[str], None]) -> str:
        deadline = self._clock() + timeout_s
        polls = 0
        while self._clock() < deadline:
            if self._health(url):
                say("Lumine 2 is up.")
                return url
            if not self.state.pod_id:
                break
            polls += 1
            if polls % 6 == 0:
                failure, last = self._pod_log()
                if failure:
                    raise RuntimeError(f"the game pod failed to start: {failure}")
                if last:
                    say(last)
            self._sleep(POLL_S)
        raise RuntimeError(f"the Lumine 2 server did not come up in {timeout_s / 60:.0f} min")

    def _pod_log(self) -> tuple[str, str]:
        """The failure the start script reported, if any, and its last progress line."""
        try:
            out = self._gpu.exec(
                self.state.pod_id, f"tail -n 200 {POD_LOG} 2>/dev/null", timeout=15
            )
        except Exception:
            return "", ""
        lines = [line for line in str(out.get("stdout") or "").splitlines() if line.strip()]
        for line in reversed(lines):
            if line.startswith(FAILED):
                return line[len(FAILED) + 1 :].strip() or "unknown", ""
        progress = [line for line in lines if line.startswith("body: ")]
        return "", progress[-1][len("body: ") :] if progress else ""

    def beat(self) -> None:
        """Tell the pod's watchdog Core still wants it."""
        if not self.state.pod_id:
            return
        try:
            heartbeat = self._gpu.defaults["heartbeat"]
            self._gpu.exec(self.state.pod_id, f"touch {heartbeat}", timeout=10)
        except Exception as e:
            logger.warning(f"Body: could not touch the game pod's heartbeat ({e})")

    def stop(self, because: str = "stopped") -> None:
        """End the game pod. Everything worth keeping is on the volume."""
        pod_id = self.state.pod_id
        if not pod_id:
            return
        try:
            self._gpu.terminate(pod_id)
            logger.info(f"Body: game pod {pod_id} terminated ({because})")
        except Exception as e:
            logger.warning(f"Body: could not terminate game pod {pod_id} ({e})")
        self._forget()

    def _forget(self) -> None:
        self.state = PodState()
        save_state(self._path, self.state)
