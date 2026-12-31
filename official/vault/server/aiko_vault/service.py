"""Everything Core may ask of the vault, and everything the vault answers.

A request is `{"op": ..., ...}`, an answer is one of

- `{"ok": ...}`: what the operation gives, see each method;
- `{"refused": <word>, ...}`: a step not taken (`vault_step.StepRefused`);
- `{"error": <sentence>, "unavailable": bool}`: it could not be done. The sentence is one
  of the vault's own; of an unexpected error only the kind is told, since its text
  could quote a value.

No code and no new value comes this way, and no value leaves it but one: `wait` hands over a
secret the owner asked to hear and confirmed, once, for Aiko's voice. Everything else
goes between the vault's page and this process, sealed (`pages.py`).
"""

import asyncio
from collections.abc import Awaitable, Iterable
from pathlib import Path
from typing import Any

from loguru import logger

from aiko_vault import vault_traces
from aiko_vault.vault import Vault, VaultError, VaultUnavailable
from aiko_vault.vault_step import ALOUD, GIVE, StepRefused, StepRequest, VaultStep

#: How long Core waits to hear that a confirmed secret is on the screen.
SEEN_S = 3.0


async def told(op: str, work: Awaitable[Any]) -> dict[str, Any]:
    """The answer `work` gives, or why there is none; never the text of an unexpected error."""
    try:
        return {"ok": await work}
    except StepRefused as e:
        return {**e.more, "refused": e.reason}
    except VaultError as e:
        return {"error": str(e), "unavailable": isinstance(e, VaultUnavailable)}
    except Exception as e:  # noqa: BLE001 - its text may quote a value: a kind only
        logger.error(f"Vault: «{op}» failed ({type(e).__name__})")
        return {"error": "the vault failed", "unavailable": False}


class Service:
    def __init__(self, names: Path, look_in: Iterable[Path], store=None):
        """Args:
        names: The list of names. Where it lies also tells which entries of the
            store are this vault's (`vault.core_mark`).
        look_in: Where to look whether a value was left, after one is given.
        store: The system's credential store unless given.
        """
        self.vault = Vault(names, store)
        self.step = VaultStep(self.vault)
        self._requests: dict[str, StepRequest] = {}
        # The latest request: whether the page drew its value.
        self._seen: dict[str, asyncio.Event] = {}
        places = list(look_in)
        vault_traces.places = lambda: places

    async def answer(self, request: dict[str, Any]) -> dict[str, Any]:
        op = str(request.get("op"))
        fields = {key: value for key, value in request.items() if key != "op"}
        if op in ("wait", "seen"):
            return await told(op, getattr(self, op)(**fields))
        if op not in OPERATIONS:
            return {"error": "the vault knows no such request", "unavailable": False}
        return await told(op, asyncio.to_thread(getattr(self, op), **fields))

    # ---- the list ------------------------------------------------------------

    def available(self) -> bool:
        """Whether this computer has a safe place for secrets."""
        return self.vault.available()

    def names(self) -> list[dict[str, Any]]:
        """Every secret's id, name and date."""
        return [secret.as_dict() for secret in self.vault.list()]

    def find(self, name: str) -> dict[str, Any] | None:
        """The secret meant by the owner's own words, or nothing rather than another one."""
        found = self.vault.find(str(name))
        return found.as_dict() if found else None

    # ---- the owner's proof -----------------------------------------------------

    def ready(self) -> bool:
        """Whether a code is set."""
        return self.step.ready()

    def has_biometry(self, device: str) -> bool:
        """Whether a face or a finger on `device` opens the vault."""
        return self.step.has_biometry(device)

    def begin(self, device: str, **more: Any) -> dict[str, Any]:
        """A secret was asked for: the vault's page on `device` asks for the code."""
        request = self.step.begin(GIVE, device, **more)
        self._requests = {k: r for k, r in self._requests.items() if not r.outcome}
        self._requests[request.id] = request
        self._seen = {request.id: asyncio.Event()}
        shown = request.for_app()
        return {key: shown[key] for key in ("id", "secret", "delivery", "seconds")}

    async def wait(self, id: str) -> dict[str, Any]:
        """How a request ended; with the value, once, if the owner asked to hear it."""
        request = self._requests.get(id)
        if request is None:
            return {"outcome": "ended", "delivery": "", "value": ""}
        outcome = await request.answered()
        value, request.value = request.value, ""
        said = outcome == "confirmed" and request.delivery == ALOUD
        return {
            "outcome": outcome,
            "delivery": request.delivery,
            "value": value if said else "",
        }

    async def seen(self, id: str) -> bool:
        """Whether the page says that the value is on the screen."""
        shown = self._seen.get(id)
        try:
            return shown is not None and await asyncio.wait_for(shown.wait(), SEEN_S)
        except TimeoutError:
            return False

    def shown(self, id: str) -> None:
        """The page drew the value; on the event loop."""
        if id in self._seen:
            self._seen[id].set()

    def end(self, id: str) -> None:
        """Nobody waits for this one any more: the conversation is over."""
        request = self._requests.pop(id, None)
        if request is not None:
            request.end("ended")
            request.value = ""

    def cancel(self, id: str, device: str) -> None:
        self.step.cancel(id, device)

    def forget_device(self, device: str) -> bool:
        """A device was taken back; whether nothing of it is left."""
        return self.step.forget_device(device)

    def offer(
        self, version: str, commit: str, sha256: str, now: str = "", older: bool = False
    ) -> None:
        """Core has a new version of the vault: the page asks the owner's code for it."""
        self.step.offer(str(version), str(commit), str(sha256), str(now), older is True)

    def confirmed(self, sha256: str) -> bool:
        """Whether the code confirmed the package with this SHA-256."""
        return self.step.confirmed(str(sha256))


#: The operations by name; nothing else can be asked for.
OPERATIONS = frozenset(
    "available names find ready has_biometry begin end cancel forget_device offer confirmed".split()
)
