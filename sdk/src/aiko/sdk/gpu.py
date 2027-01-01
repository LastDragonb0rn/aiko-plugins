# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Rented GPUs on the person's RunPod account, for plugins (SDK 1.7).

A plugin that declares `gpu = ["runpod"]` in its manifest's `[permissions]`
gets `ctx.gpu`: it may create, ask about, run commands in and end pods on the
RunPod account whose key the person gave Core. The key itself is never handed
over. The same volume, cloud and time limit as her own pods apply, and the
watchdog script ends a pod whose heartbeat goes quiet, so a pod outlives
neither a crashed Core nor `max_hours`.

Every call here blocks (HTTP); call it with `asyncio.to_thread`.
"""

from typing import Any, Protocol


class GpuKeyRefused(RuntimeError):
    """RunPod does not accept the key (SDK 1.39)."""


class GpuBackend(Protocol):
    def available(self) -> bool: ...

    def call(self, method: str, *args: Any, **kwargs: Any) -> Any: ...

    def defaults(self) -> dict[str, Any]: ...

    def set_key(self, key: str) -> None: ...

    def forget_key(self) -> None: ...


class GpuPods:
    """`ctx.gpu`: pods on the person's RunPod account."""

    def __init__(self, backend: GpuBackend):
        self._backend = backend
        #: Whether the plugin declared "account" too; set by `ctx.gpu`.
        self.may_keep_key = False

    def _account(self) -> GpuBackend:
        if not self.may_keep_key:
            raise PermissionError(
                'the plugin must declare gpu = ["runpod", "account"] under [permissions]'
            )
        return self._backend

    @property
    def available(self) -> bool:
        """Whether a RunPod key is set in Core."""
        return self._backend.available()

    def create(self, body: dict[str, Any]) -> dict[str, Any]:
        """Create a pod (RunPod's REST `POST /pods` body); returns the pod."""
        return self._backend.call("create", body)

    def get(self, pod_id: str) -> dict[str, Any]:
        """A pod as RunPod describes it."""
        return self._backend.call("pod", pod_id)

    def exec(self, pod_id: str, script: str, timeout: int = 20) -> dict[str, Any]:
        """Run `script` with sh in the pod: stdout, stderr, exitCode, timedOut."""
        return self._backend.call("exec", pod_id, script, timeout=timeout)

    def terminate(self, pod_id: str) -> None:
        """End a pod. Whatever is on its volume stays."""
        self._backend.call("terminate", pod_id)

    def stop(self, pod_id: str) -> None:
        """Stop a pod but keep it and its disk (SDK 1.39)."""
        self._backend.call("stop", pod_id)

    def resume(self, pod_id: str) -> dict[str, Any]:
        """Start a stopped pod again on its host; fails when its GPU was taken (SDK 1.39)."""
        return self._backend.call("resume", pod_id)

    def types(self) -> list[dict[str, Any]]:
        """What can be rented (SDK 1.39): `id`, `name`, `gb` and `price` in dollars an hour."""
        return self._backend.call("prices")

    def account(self) -> dict[str, Any]:
        """The person's account (SDK 1.39): `balance` in dollars; None if the key may not see it."""
        return self._backend.call("account")

    def set_key(self, key: str) -> None:
        """Keep the person's key in Core, once RunPod accepts it (SDK 1.39).

        Needs `gpu = ["runpod", "account"]`. The key is kept in the system's own
        credential store, for every plugin that rents, and never read back.

        Raises:
            GpuKeyRefused: RunPod does not accept it; what was kept stays.
        """
        self._account().set_key(key)

    def forget_key(self) -> None:
        """Delete the key Core keeps (SDK 1.39; needs "account")."""
        self._account().forget_key()

    @staticmethod
    def proxy_url(pod_id: str, port: int) -> str:
        """A pod's HTTP port, as RunPod's HTTPS proxy serves it."""
        return f"https://{pod_id}-{port}.proxy.runpod.net"

    @property
    def defaults(self) -> dict[str, Any]:
        """What her own pods use, for a plugin's pod to match.

        `cloud` ("SECURE"/"COMMUNITY"), `mounts` (the create body's volumes,
        possibly empty), `volume` (where the volume that keeps models is
        mounted, or ""), `folder` (this plugin's own folder on that volume, for
        weights and caches that the next pod reuses, or ""), `max_hours`,
        `idle_minutes` (SDK 1.39), `heartbeat` (the file to touch to keep the pod alive) and `watchdog` (Python source that ends the pod when
        the heartbeat is older than `AIKO_GRACE` seconds or `AIKO_LIMIT` has
        passed; run it in the pod with those set, as Core's own pods do).
        """
        return self._backend.defaults()
