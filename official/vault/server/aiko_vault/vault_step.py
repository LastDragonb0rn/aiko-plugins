"""The vault's second step: a secret is given only after the owner confirms it.

A voice can be recorded, and an open app can be typed in by anyone. So Core
makes a request, and the app on the device in the conversation answers it with
the vault code or with a key that only the owner's face or finger opens.
The rules:

- the proof and the opening are one call: Core returns the value sealed to the
  very key the proof was made for, so a stolen request opens nothing;
- one proof gives one secret, or five minutes of changes in Settings;
- it runs only over loopback or Core's pinned TLS, never over plain HTTP,
  where somebody in the middle could swap the keys and read the code;
- the code's record (what it locks, never the code) and the devices' public keys
  are in the system's credential store. `vault.json` only says that a code is
  set: with the record gone the vault is closed, not open;
- the values are locked by the code together with random bytes that only the
  owner's devices keep (`_Opened.half`), so whoever copies everything on this
  computer cannot even check a guess at the code: there is no hash of it. The
  first device brings its bytes with the code; every next one is let in from a
  device that opens the vault already (`ADMIT`);
- wrong codes are counted before they are checked, and the count survives a
  restart;
- nothing here logs a code, and the brain never learns which way was used.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import secrets as _random
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from loguru import logger

from aiko_vault.vault import (
    LOCK_INFO,
    Vault,
    VaultError,
    core_mark,
    new_private,
    public_raw,
    seal_for,
    seen,
    shared_key,
    write_over,
)
from aiko_vault.vault_traces import look_for_traces

SERVICE = "aiko-vault-step"
RECORD = "code"
PROTOCOL = "aiko-vault-step-1"
REQUEST_TTL_S = 60.0
EDIT_S = 300.0
CODE_DIGITS = 6
# Every so many wrong codes in a row lock it, each time for longer (owner, 2026-12-28).
TRIES = 5
LOCKS_S = (60, 10 * 60, 60 * 60, 6 * 60 * 60, 24 * 60 * 60)
# How long a new device waits to be let in from one that opens the vault.
ASKING_TTL_S = 600.0
MAX_SHARES = 30
# scrypt at OWASP's minimum: 128 MB a try, about half a second on a home PC.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**17, 8, 1

GIVE, SETUP, EDIT, CODE, ENROL = "give", "setup", "edit", "code", "enrol"
ADMIT = "admit"
#: A new version of the vault itself; only on the vault's own page, and only by the code.
UPDATE = "update"
#: What Settings may ask for; `give` starts only in a conversation.
SETTINGS_PURPOSES = frozenset({SETUP, EDIT, CODE, ENROL, ADMIT})
ALOUD, SHOWN = "aloud", "shown"


def service_for(home: Path) -> str:
    """The credential store's name for the code of the Core that lives in `home` (`core_mark`)."""
    return SERVICE + core_mark(home)


class StepRefused(Exception):
    """Why a step was not taken: a word for the app, never anything typed."""

    def __init__(self, reason: str, **more: int):
        """Args:
        reason: "gone", "insecure", "busy", "wrong", "locked", "voice",
            "weak", "unset", "set", "closed", "device", "new" or "bad".
        **more: Numbers for the app: `left` tries, `seconds` of a lock.
        """
        super().__init__(reason)
        self.reason = reason
        self.more = more


@dataclass
class StepRequest:
    """One thing waiting for the owner; lives only in memory."""

    purpose: str
    device: str
    secret_id: str = ""
    conversation: str = ""
    delivery: str = ""
    # The voice was not close enough to the owner's: a code will not do.
    biometry_only: bool = False
    # What opens the vault (`words`): by it the app finds what the vault's page kept on
    # this device, when that page is not the one in use any more.
    words: list[str] = field(default_factory=list)
    id: str = field(default_factory=lambda: _random.token_urlsafe(16))
    nonce: str = field(default_factory=lambda: base64.b64encode(_random.token_bytes(32)).decode())
    until: float = field(default_factory=lambda: time.monotonic() + REQUEST_TTL_S)
    private: Any = field(default_factory=new_private)
    # To be said aloud, from the confirmation until it is said.
    value: str = field(default="", repr=False)
    # "" while waiting, then "confirmed" or "ended".
    outcome: str = ""
    _told: list[Callable[[], object]] = field(default_factory=list)

    def for_app(self, name: str = "") -> dict[str, Any]:
        """What the app needs to prove it."""
        return {
            "id": self.id,
            "nonce": self.nonce,
            "purpose": self.purpose,
            "secret": self.secret_id,
            "name": name,
            "conversation": self.conversation,
            "device": self.device,
            "delivery": self.delivery,
            "biometry_only": self.biometry_only,
            "words": self.words,
            "key": base64.b64encode(public_raw(self.private)).decode(),
            "seconds": max(0, int(self.until - time.monotonic())),
        }

    def end(self, outcome: str) -> None:
        if not self.outcome:
            self.outcome = outcome
            for tell in self._told:
                tell()

    async def answered(self) -> str:
        """Wait for the owner, a minute at most: "confirmed" or "ended"."""
        loop = asyncio.get_running_loop()
        done = asyncio.Event()
        # `end` may come from another thread (a device taken back).
        self._told.append(lambda: loop.call_soon_threadsafe(done.set))
        if not self.outcome:
            try:
                await asyncio.wait_for(done.wait(), max(0.0, self.until - time.monotonic()))
            except TimeoutError:
                self.end("ended")
        return self.outcome


def proof_bytes(request: StepRequest, pin: str, delivery: str, app_key: bytes) -> bytes:
    """What both sides sign or bind: each field after its length, in this order.

    `app/packages/core/src/vaultStep.ts` builds the same bytes; one fixed
    example is in the tests of both.
    """
    fields = (
        PROTOCOL.encode(),
        pin.encode(),
        request.purpose.encode(),
        request.id.encode(),
        request.nonce.encode(),
        request.secret_id.encode(),
        request.conversation.encode(),
        request.device.encode(),
        delivery.encode(),
        hashlib.sha256(app_key).digest(),
    )
    return b"".join(len(part).to_bytes(4, "big") + part for part in fields)


def _page_bytes(request: StepRequest, delivery: str) -> bytes:
    """The same for the vault's page, whose way to this process is sealed by itself."""
    return proof_bytes(request, "page", delivery, b"")


def too_simple(code: str) -> bool:
    """A code people try first: one digit, a run, or a short piece repeated."""
    steps = {(int(b) - int(a)) % 10 for a, b in zip(code, code[1:], strict=False)}
    repeated = any(code == code[:n] * (len(code) // n) for n in (1, 2, 3))
    return repeated or steps in ({1}, {9}) or len(set(code)) < 3


def _is_code(code: object) -> bool:
    return isinstance(code, str) and len(code) == CODE_DIGITS and code.isascii() and code.isdigit()


def _bytes(text: object) -> bytes:
    try:
        return base64.b64decode(str(text or ""), validate=True)
    except ValueError:
        raise StepRefused("bad") from None


def _hash(code: str, salt: bytes, pepper: bytes) -> tuple[bytes, bytes]:
    """The key the code locks with, second; first, what records from before C341 check it by."""
    peppered = hmac.new(pepper, code.encode(), hashlib.sha256).digest()
    # Not `hashlib.scrypt`: the same bytes, but 1.8 s against 0.4 s on Windows.
    both = Scrypt(salt=salt, length=64, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P).derive(peppered)
    return both[:32], both[32:]


def _text(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _in_background(job: Callable[[], None]) -> None:
    threading.Thread(target=job, name="vault-tidy", daemon=True).start()


class _Wrong(Exception):
    """The key does not open what is locked."""


def _lock(key: bytes, raw: bytes) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    iv = _random.token_bytes(12)
    return _text(iv + AESGCM(key).encrypt(iv, raw, LOCK_INFO))


def _unlock(key: bytes, locked: object) -> bytes:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    data = _bytes(locked)
    try:
        return AESGCM(key).decrypt(data[:12], data[12:], LOCK_INFO)
    except (InvalidTag, ValueError):
        raise _Wrong from None


def _wrap(key: bytes, private) -> str:
    """The vault's private key, locked by `key`."""
    return _lock(key, private.private_numbers().private_value.to_bytes(32, "big"))


def _unwrap(key: bytes, wrapped: object):
    from cryptography.hazmat.primitives.asymmetric import ec

    return ec.derive_private_key(int.from_bytes(_unlock(key, wrapped), "big"), ec.SECP256R1())


def _share(text: object) -> bytes:
    """The random bytes a device keeps; Core has only what they lock."""
    share = _bytes(text)
    if len(share) != 32:
        raise StepRefused("device")
    return share


def _share_id(share: bytes) -> str:
    return hmac.new(share, b"aiko-vault-share-id", hashlib.sha256).hexdigest()[:16]


def _share_key(share: bytes) -> bytes:
    """Locks `half`; the share itself locks the private key for a face or a finger."""
    return hmac.new(share, b"aiko-vault-share-key", hashlib.sha256).digest()


def _word(text: object) -> str:
    """A page's own word for bytes it masked, or for those of a finger (`VaultStep.words`)."""
    word = str(text or "")
    if not re.fullmatch("[0-9a-f]{12,32}", word):
        raise StepRefused("bad")
    return word


@dataclass
class _Mine:
    """The bytes a device keeps from now on, and how: masked by the code on the vault's page.

    Each time they are masked they are new ones. The same bytes under two codes, or once open
    and once masked, would let whoever has copies of both find the code with no try counted.
    """

    share: bytes
    masked: bool = False
    word: str = ""

    @classmethod
    def brought(cls, given: dict[str, Any], *, page: bool) -> _Mine:
        share = _share(given.get("new_share") or given.get("share"))
        return cls(share, True, _word(given.get("word"))) if page else cls(share)

    def entry(self, half: bytes, device: str) -> dict[str, Any]:
        kept = {"lock": _lock(_share_key(self.share), half), "device": device}
        return {**kept, "masked": True, "word": self.word} if self.masked else kept


@dataclass
class _Opened:
    """What a right proof opens, for the time of one call."""

    private: Any
    # Without it the code opens nothing; kept locked by each device's bytes.
    # None for an app from before C341, which brings none.
    half: bytes | None
    # The entry of the bytes that proved it.
    used: str = ""


@dataclass
class _Asking:
    """A device the vault does not know, waiting to be let in; only in memory."""

    share: bytes
    device: str
    until: float
    admitted: bool = False
    # Not made of the bytes: whoever noted it could check guesses at them by it.
    id: str = field(default_factory=lambda: _random.token_hex(8))
    # From the vault's page, which keeps them masked by the code.
    masked: bool = False


def _public_key(raw: bytes):
    from cryptography.hazmat.primitives.asymmetric import ec

    try:
        return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)
    except ValueError:
        raise StepRefused("bad") from None


class VaultStep:
    """The code, the devices' keys, and the one request that may wait."""

    def __init__(self, vault: Vault | Callable[[], Vault], clock: Callable[[], float] = time.time):
        self._own_vault = vault
        self._clock = clock
        self._lock = threading.RLock()
        self._request: StepRequest | None = None
        self._edits: dict[str, float] = {}
        self._rewritten = False
        self._new: _Asking | None = None
        self._offer: dict[str, Any] | None = None
        self._confirmed = ""

    @property
    def vault(self) -> Vault:
        return self._own_vault() if callable(self._own_vault) else self._own_vault

    @property
    def service(self) -> str:
        return service_for(self.vault.path.parent)

    # ---- the record ------------------------------------------------------------

    def _get(self, name: str) -> dict[str, Any] | None:
        try:
            text = self.vault.backend().get_password(self.service, name)
        except VaultError:
            raise
        except Exception:  # noqa: BLE001 - a store that cannot be read is not "no code"
            raise VaultError("the system's credential store could not be read") from None
        if not text:
            return None
        try:
            found = json.loads(text)
        except ValueError:
            found = None
        if not isinstance(found, dict):
            raise StepRefused("closed")
        return found

    def _put(self, name: str, record: dict[str, Any]) -> None:
        try:
            write_over(self.vault.backend(), self.service, name, json.dumps(record))
        except VaultError:
            raise
        except Exception:  # noqa: BLE001
            raise VaultError("the system's credential store refused the vault code") from None

    def _drop(self, name: str) -> None:
        try:
            self.vault.backend().delete_password(self.service, name)
        except VaultError:
            raise
        except Exception:  # noqa: BLE001 - most stores raise for what is not there
            if self._get(name) is not None:
                raise VaultError(
                    "the system's credential store could not delete the vault code"
                ) from None

    def _record(self) -> dict[str, Any]:
        """The code's record; refuses when there is none."""
        record = self._get(RECORD)
        if record is None:
            raise StepRefused("closed" if self.vault.step_set() else "unset")
        return record

    def ready(self) -> bool:
        """Whether a code is set and its record is there."""
        try:
            with self._lock:
                self._record()
        except (StepRefused, VaultError):
            return False
        return True

    def state(self, device: str) -> dict[str, Any]:
        """What Settings shows on `device`."""
        with self._lock:
            state = {
                "code": False,
                "closed": False,
                "locked": 0,
                "biometry": False,
                "own_key": self._has_own_key(device),
                "editing": self.may_edit(device),
                "asking": None,
                "vault": "",
                "words": [],
                "bare": False,
                # Wrong codes since the last right proof, and when the last one was.
                "wrong": 0,
                "wrong_at": 0,
                "update": self._offer,
            }
            try:
                record = self._record()
                state["vault"], state["words"] = self.vault.mark(), self.words(device)
                # From before C341: the first right code brings this device's bytes in.
                state["bare"] = "shares" not in record and device != ""
                if record.get("shares") == []:
                    # Every device that could open it was taken back.
                    raise StepRefused("closed")
                state["code"] = True
                state["wrong"] = int(record.get("wrong", 0))
                state["wrong_at"] = int(record.get("locked_at", 0)) if state["wrong"] else 0
                asking = self._asking()
                if asking is not None and (asking.device != device or not state["own_key"]):
                    state["asking"] = {"id": asking.id, "device": asking.device}
                state["locked"] = self._locked_for(record)
                state["biometry"] = self.has_biometry(device)
            except StepRefused as e:
                state["closed"] = e.reason == "closed"
            except VaultError:
                state["closed"] = self.vault.step_set()
            return state

    @staticmethod
    def _has_own_key(device: str) -> bool:
        # "" is the app on this very machine, "hub" the shared key: neither
        # is one device that could be taken back.
        return device not in ("", "hub")

    def has_biometry(self, device: str) -> bool:
        """Whether a face or a finger on `device` opens the vault.

        A key from before the values were locked opens nothing, so it is no key.
        """
        if not self._has_own_key(device):
            return False
        return bool((self._get(f"key:{device}") or {}).get("lock"))

    def _locked_for(self, record: dict[str, Any]) -> int:
        since, seconds = float(record.get("locked_at", 0)), float(record.get("locked_for", 0))
        # A clock set back does not make a lock shorter: it only ends at its end.
        return max(0, int(since + seconds - self._clock() + 0.999)) if seconds else 0

    # ---- requests --------------------------------------------------------------

    def begin(
        self,
        purpose: str,
        device: str,
        *,
        secret_id: str = "",
        conversation: str = "",
        delivery: str = "",
        biometry_only: bool = False,
    ) -> StepRequest:
        """Start waiting for the owner; an older request of the same device ends."""
        with self._lock:
            if purpose == SETUP:
                if self._get(RECORD) is not None or self.vault.step_set():
                    raise StepRefused("set")
            else:
                self._record()
            asking = self._asking()
            if purpose == ADMIT and (asking is None or asking.id != secret_id):
                raise StepRefused("gone")
            if purpose == UPDATE:
                self._offered(secret_id)
            if purpose == ENROL and not self._has_own_key(device):
                raise StepRefused("device")
            waiting = self._waiting()
            if waiting is not None:
                if waiting.device != device:
                    raise StepRefused("busy")
                waiting.end("ended")
            self._request = StepRequest(
                purpose=purpose,
                device=device,
                secret_id=secret_id,
                conversation=conversation,
                delivery=delivery,
                biometry_only=biometry_only,
                words=self.words(device),
            )
            return self._request

    def _asking(self) -> _Asking | None:
        if self._new is not None and self._new.until < time.monotonic():
            self._new = None
        return self._new

    def _waiting(self) -> StepRequest | None:
        request = self._request
        if request is None or request.outcome or request.until < time.monotonic():
            return None
        return request

    def cancel(self, request_id: str, device: str) -> None:
        with self._lock:
            request = self._waiting()
            if request is not None and request.id == request_id and request.device == device:
                request.end("ended")

    def confirm(self, body: dict[str, Any], *, device: str, pin: str) -> dict[str, Any]:
        """Check the owner's proof and do what it was for.

        Args:
            body: `id`, `key` (the app's one-time key), `delivery`, `iv` and
                `data` (sealed: `code`, `new_code`, `device_key`, `share`, `keeps`), and
                `signature` by the device's own key instead of a code.
            device: Whose key the call came with.
            pin: Core's TLS pin when the call came over TLS, else "".

        Returns:
            The value sealed to the app's key for a secret, else nothing.
        """
        started = time.perf_counter()
        with self._lock:
            request = self._waiting()
            if (
                request is None
                or not hmac.compare_digest(request.id.encode(), str(body.get("id", "")).encode())
                or request.device != device
            ):
                raise StepRefused("gone")
            delivery = str(body.get("delivery", ""))
            # The owner may ask for quieter than what they said, never louder.
            if delivery != request.delivery and (request.delivery, delivery) != (ALOUD, SHOWN):
                raise StepRefused("bad")
            app_key = _bytes(body.get("key"))
            bound = proof_bytes(request, pin, delivery, app_key)
            sealed = self._unsealed(request, app_key, body, bound)
            opened = None
            self._may_admit(request)
            if request.purpose != SETUP:
                opened = self._check(request, body.get("signature"), sealed, bound)
            answer = self._do(request, sealed, str(body.get("key")), opened, delivery)
            request.delivery = delivery
            request.end("confirmed")
            took = time.perf_counter() - started
            logger.info(f"Vault: step «{request.purpose}» confirmed, checked in {took:.1f} s")
            return answer

    # ---- the vault's own page, which speaks to this process sealed -----------------

    def prove(self, request_id: str, given: dict[str, Any], *, device: str) -> dict[str, Any]:
        """As `confirm`, from the vault's own page, whose every message is sealed already.

        The page keeps its bytes masked by the code (`seal.js`), so a wrong code brings
        wrong bytes. Bytes the vault does not know are therefore a wrong code and count as
        one: told apart from it, they would let whoever holds the masked bytes try codes for
        free. A device that is new asks by `ask_in`, which says nothing about its bytes.

        Args:
            request_id: What `begin` gave.
            given: `code`, `new_code` and `share`, as the purpose needs, or in place of the
                code a `signature` of `to_sign` and the `finger` bytes of this device; with a
                right code `new_share` and its `word`, which take the place of `share`, and
                `new_finger` with its `finger_word`; `quiet` for a secret asked for aloud
                that is only to be shown.
            device: Whose page it is.

        Returns:
            `{"value"}` for a secret, else nothing.
        """
        started = time.perf_counter()
        with self._lock:
            request = self._mine(request_id, device)
            # Quieter than what they said, never louder.
            for name in ("code", "new_code"):
                if _is_code(given.get(name)):
                    seen(given[name])
            delivery = SHOWN if given.get("quiet") is True else request.delivery
            opened = None
            self._may_admit(request)
            if request.purpose != SETUP:
                by_key = bool(given.get("signature"))
                if by_key and request.purpose == UPDATE:
                    raise StepRefused("bad")
                opened = (
                    self._check_key(request, given, delivery)
                    if by_key
                    else self._check_page(request, given, page=True)
                )
            answer = self._do(request, given, None, opened, delivery)
            request.delivery = delivery
            request.end("confirmed")
            took = time.perf_counter() - started
            logger.info(
                f"Vault: step «{request.purpose}» confirmed on the vault's page, "
                f"checked in {took:.1f} s"
            )
            return answer

    def _may_admit(self, request: StepRequest) -> None:
        """Whether the waiting device can be let in, before the proof changes anything."""
        if request.purpose != ADMIT:
            return
        asking = self._asking()
        if asking is None or asking.id != request.secret_id:
            raise StepRefused("gone")
        if len(self._record().get("shares", [])) >= MAX_SHARES:
            raise StepRefused("device")
        # It must not run out while the code is checked.
        asking.until = max(asking.until, time.monotonic() + REQUEST_TTL_S)

    def _mine(self, request_id: str, device: str) -> StepRequest:
        request = self._waiting()
        if request is None or request.id != request_id or request.device != device:
            raise StepRefused("gone")
        return request

    def to_sign(self, request_id: str, device: str, *, quiet: bool = False) -> str:
        """What the key behind this device's face or finger signs for one waiting request."""
        with self._lock:
            request = self._mine(request_id, device)
            if not self.has_biometry(device):
                raise StepRefused("device")
            return _text(_page_bytes(request, SHOWN if quiet else request.delivery))

    def _check_key(self, request: StepRequest, given: dict[str, Any], delivery: str) -> _Opened:
        """A face or a finger: the signature proves it, the device's `finger` bytes open the vault.

        Those bytes lie open on the device, so they are others than its `share`: they give
        nothing to guess the code with. `half` stays shut: no device is let in this way.
        """
        if request.purpose == ADMIT:
            raise StepRefused("device")
        bound = _page_bytes(request, delivery)
        kept = self._check_signature(request, _bytes(given["signature"]), bound)
        try:
            private = _unwrap(_share(given.get("finger")), kept.get("lock"))
        except _Wrong:
            raise StepRefused("device") from None
        return self._proved(request, private, None)

    def _check_page(self, request: StepRequest, given: dict[str, Any], *, page: bool) -> _Opened:
        """A code with bytes that were masked by it, from the vault's page or from the app."""
        record = self._record()
        if request.biometry_only:
            raise StepRefused("voice")
        if "shares" not in record:
            return self._check_bare(request, given)
        if locked := self._locked_for(record):
            raise StepRefused("locked", seconds=locked)
        if not _is_code(given.get("code")):
            raise StepRefused("bad")
        share = _share(given.get("share"))
        name = _share_id(share)
        mine = _Mine.brought(given, page=page) if given.get("new_share") else None
        if mine is None and (request.purpose == CODE or not page):
            raise StepRefused("bad")  # see `_Mine`
        if mine is not None and mine.share == share:
            raise StepRefused("bad")
        # Counted before anything looks at the bytes: a store that refuses it tells nothing.
        record = self._one_more_wrong(record)
        self._put(RECORD, record)
        kept = self._get(f"share:{name}") if name in record["shares"] else None
        try:
            if kept is None:
                raise _Wrong
            half = _unlock(_share_key(share), kept.get("lock"))
            key = _hash(str(given["code"]), _bytes(record.get("salt")), half)[1]
            private = _unwrap(key, record.get("lock"))
        except _Wrong:
            raise self._was_wrong(record) from None
        if mine is not None and request.purpose != CODE:
            self._instead(name, mine, half, request.device)
            name = _share_id(mine.share)
        elif kept.get("device") != request.device:
            # Paired anew: taking the old pairing back must not shut it out.
            self._put(f"share:{name}", {**kept, "device": request.device})
        self._relock(request, given, private)
        return self._proved(request, private, half, name)

    def _check_bare(self, request: StepRequest, given: dict[str, Any]) -> _Opened:
        """The first right code of a vault from before C341, on its own page."""
        if not request.device:
            raise StepRefused("device")  # its bytes would lie beside what they lock
        mine = _Mine.brought(given, page=True)
        private = self._check_code(given.get("code"), None)
        half = self._keep(str(given["code"]), private, None, mine, request.device)
        # Not later: the page finds its bytes by what this writes (`Vault.mark`).
        self.vault.lock_to(_text(public_raw(private)))
        self._relock(request, given, private)
        return self._proved(request, private, half, _share_id(mine.share))

    def _relock(self, request: StepRequest, given: dict[str, Any], private) -> None:
        """After a right code: what a face or a finger opens here is locked to other bytes.

        The app used its one share for the code and for the finger; the vault's page has two.
        """
        if not given.get("new_finger") or not self.has_biometry(request.device):
            return
        name, lock = f"key:{request.device}", _wrap(_share(given["new_finger"]), private)
        kept = {**(self._get(name) or {}), "lock": lock}
        kept.pop("word", None)
        if given.get("finger_word"):
            kept["word"] = _word(given["finger_word"])
        self._put(name, kept)

    def knows(self, share: object) -> bool:
        """Whether bytes that a device keeps in the open, as the app did, open the vault."""
        with self._lock:
            return self._open_entry(_share(share), self._record()) is not None

    def ask_in(self, share: object, device: str) -> _Asking:
        """A page with new bytes asks to be let in; the owner allows it on another device."""
        with self._lock:
            self._record()
            raw, asking = _share(share), self._asking()
            if asking is not None and asking.device != device:
                raise StepRefused("busy")
            self._new = _Asking(raw, device, time.monotonic() + ASKING_TTL_S, masked=True)
            waiting = self._waiting()
            if waiting is not None and waiting.device == device:
                # The device that lets it in confirms next: this one must not hold the place.
                waiting.end("ended")
            logger.info("Vault: a device it does not know yet asks to be let in")
            return self._new

    def asked(self, device: str) -> StepRequest | None:
        """The secret that waits for its owner on `device`, for the vault's page."""
        with self._lock:
            request = self._waiting()
            if request is None or request.purpose != GIVE or request.device != device:
                return None
            return request

    def words(self, device: str) -> list[str]:
        """The words of everything masked that opens the vault now, and of `device`'s finger.

        A page makes up a word for bytes each time it masks them and writes both down before
        it sends them, so after a lost answer it finds here what the vault took. A word is not
        made of the bytes: it tells nobody whether a guess at them is right.
        """
        try:
            entries = [*self._entries(self._record()).values()]
        except (StepRefused, VaultError):
            return []
        if self._has_own_key(device):
            entries.append(self._get(f"key:{device}") or {})
        return sorted({str(entry["word"]) for entry in entries if entry.get("word")})

    def _unsealed(
        self, request: StepRequest, app_key: bytes, body: dict[str, Any], bound: bytes
    ) -> dict[str, Any]:
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        try:
            key = shared_key(request.private, app_key, PROTOCOL.encode())
            plain = AESGCM(key).decrypt(_bytes(body.get("iv")), _bytes(body.get("data")), bound)
            sealed = json.loads(plain)
        except (InvalidTag, ValueError, VaultError):
            request.end("ended")
            raise StepRefused("bad") from None
        if not isinstance(sealed, dict):
            raise StepRefused("bad")
        for name in ("code", "new_code"):
            if _is_code(sealed.get(name)):
                seen(sealed[name])
        return sealed

    def _check(
        self, request: StepRequest, signature: object, sealed: dict[str, Any], bound: bytes
    ) -> _Opened:
        """Refuse a proof that is not the owner's; what opens the vault for one that is."""
        record = self._record()
        half, used = None, ""
        if signature and sealed.get("finger"):
            # The page's bytes for a finger, brought by the app: they open no `half`.
            if request.purpose == ADMIT:
                raise StepRefused("device")
        elif sealed.get("masked") and not signature:
            # Back from the vault's page: the app unmasked them by the typed code, so they
            # are judged as there, wrong ones as a wrong code. The app's open ones take their
            # place after a right one. An app that hides where they come from gains nothing:
            # masked ones are unknown to `_half`.
            return self._check_page(request, sealed, page=False)
        elif "shares" in record:
            if sealed.get("keeps") is not True:
                # An app from before C341 shows this as «it did not work», so in a
                # conversation she says what to do (`core/secret_voice.py`).
                request.end("outdated")
                raise StepRefused("device")
            share = _share(sealed.get("share"))
            half, used = self._half(request, record, share), _share_id(share)
        if signature:
            kept = self._check_signature(request, _bytes(signature), bound)
            try:
                own = sealed.get("finger") or sealed.get("share")
                private = _unwrap(_share(own), kept.get("lock"))
            except _Wrong:
                raise StepRefused("device") from None
        elif request.biometry_only:
            raise StepRefused("voice")
        else:
            private = self._check_code(sealed.get("code"), half)
            if half is None and sealed.get("keeps") is True and request.device:
                # From before C341: from now on the code alone opens nothing. Only
                # for an app that sends its bytes each time; an older one could
                # not open the vault afterwards. Nor for the app on this computer:
                # its bytes would lie beside what they lock, so a phone goes first.
                mine = _Mine(_share(sealed["share"]))
                half = self._keep(str(sealed["code"]), private, None, mine, request.device)
                used = _share_id(mine.share)
            self._relock(request, sealed, private)
        return self._proved(request, private, half, used)

    def _proved(self, request: StepRequest, private, half: bytes | None, used: str = "") -> _Opened:
        """The proof was right: the tries start anew, and what it opens."""
        record, public = self._record(), _text(public_raw(private))
        counted, lock = record.get("wrong"), record.get("lock")
        if request.purpose == GIVE:
            # Every entry is written four times on Windows, and the owner waits
            # for the secret: it goes out first.
            _in_background(lambda: self._tidy_later(counted, public, lock))
        else:
            self._tidy(counted, public)
        return _Opened(private, half, used)

    def _tidy(self, counted: int | None, public: str) -> None:
        """What a right proof leaves to do: the tries start anew, nothing lies open."""
        record = self._record()
        # A wrong code since then keeps its count.
        if record.get("wrong") == counted and (counted or record.get("locked_for")):
            self._put(RECORD, {**record, "wrong": 0, "locked_at": 0, "locked_for": 0})
        self._write_over_all()
        # Also what an interrupted locking left open.
        self.vault.lock_to(public)

    def _tidy_later(self, counted: int | None, public: str, lock: Any) -> None:
        with self._lock:
            try:
                if self._record().get("lock") != lock:
                    return  # erased or a new code since: this key may open nothing now
                self._tidy(counted, public)
            except Exception as e:  # noqa: BLE001 - done again at the next proof; a type only
                logger.warning(f"Vault: tidying up after a secret failed ({type(e).__name__})")

    def _half(self, request: StepRequest, record: dict[str, Any], share: bytes) -> bytes:
        """What the code needs beside it, opened by the device's own bytes."""
        name, kept = _share_id(share), self._open_entry(share, record)
        try:
            if kept is None:
                raise _Wrong
            half = _unlock(_share_key(share), kept.get("lock"))
            if kept.get("device") != request.device:
                # Paired anew: taking the old pairing back must not shut it out.
                self._put(f"share:{name}", {"lock": kept["lock"], "device": request.device})
            return half
        except _Wrong:
            # The first to ask is the one the owner sees in Settings, until it runs out.
            if self._asking() is None:
                self._new = _Asking(share, request.device, time.monotonic() + ASKING_TTL_S)
            # The device that lets it in confirms next: this one must not hold the place.
            request.end("ended")
            logger.info("Vault: a device it does not know yet asks to be let in")
            raise StepRefused("new") from None

    def _entries(self, record: dict[str, Any]) -> dict[str, dict[str, Any]]:
        """Every device's entry. All are read each time: how long it takes tells nothing."""
        return {name: self._get(f"share:{name}") or {} for name in record.get("shares", [])}

    def _open_entry(self, share: bytes, record: dict[str, Any]) -> dict[str, Any] | None:
        """The entry of bytes that a device keeps in the open. Of masked ones it says no, like
        of unknown ones: a yes would let whoever holds the masked ones try all codes for free.
        """
        found = self._entries(record).get(_share_id(share))
        return found if found and not found.get("masked") else None

    def _admit(self, share: bytes, device: str, half: bytes, masked: bool) -> None:
        """Let the device with these bytes open the vault from now on."""
        record = self._record()
        shares = record.get("shares", [])
        if len(shares) >= MAX_SHARES:
            raise StepRefused("device")
        name = _share_id(share)
        kept = {"lock": _lock(_share_key(share), half), "device": device}
        self._put(f"share:{name}", {**kept, "masked": True} if masked else kept)
        self._put(RECORD, {**record, "shares": sorted({*shares, name})})

    def _keep(
        self, code: str, private, half: bytes | None, mine: _Mine, device: str, used: str = ""
    ) -> bytes:
        """Lock `private` by `code` and `half`; without a `half`, a new one that `mine` opens.

        `used`: the entry whose bytes proved it; `mine` takes its place.
        """
        old = self._get(RECORD) or {}
        name, before = _share_id(mine.share), old.get("shares", [])
        if half is None:
            half, stay = _random.token_bytes(32), []
        else:
            # Masked by the code of before, the other devices' bytes are of no use to them.
            stay = [
                other
                for other in before
                if other != used and not (self._get(f"share:{other}") or {}).get("masked")
            ]
        # Before the record that needs it.
        self._put(f"share:{name}", mine.entry(half, device))
        salt = _random.token_bytes(16)
        self._put(
            RECORD,
            {
                "salt": _text(salt),
                "lock": _wrap(_hash(code, salt, half)[1], private),
                "shares": sorted({*stay, name}),
                "wrong": 0,
                "devices": old.get("devices", []),
            },
        )
        # The other devices are let in anew.
        self._forget_shares({*before} - {*stay, name})
        return half

    def _instead(self, used: str, mine: _Mine, half: bytes, device: str) -> None:
        """This device's new bytes in place of those that proved it: a copy of the old ones,
        masked or open, is of no use from now on."""
        name = _share_id(mine.share)
        self._put(f"share:{name}", mine.entry(half, device))
        record = self._record()
        self._put(RECORD, {**record, "shares": sorted({*record["shares"], name} - {used})})
        self._forget_shares({used} - {name})

    def _forget_shares(self, names: set[str]) -> None:
        for name in names:
            if self._get(f"share:{name}") is not None:
                self._drop(f"share:{name}")

    def _write_over_all(self) -> None:
        """Once a process: clear the copies that a version before C340 left of the records."""
        if self._rewritten:
            return
        record = self._record()
        keys = [f"key:{device}" for device in record.get("devices", [])]
        shares = [f"share:{name}" for name in record.get("shares", [])]
        for name in (RECORD, *keys, *shares):
            kept = self._get(name)
            if kept is not None:
                self._put(name, kept)
        self._rewritten = True

    def _check_signature(
        self, request: StepRequest, signature: bytes, bound: bytes
    ) -> dict[str, Any]:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec

        kept = self._get(f"key:{request.device}") if self._has_own_key(request.device) else None
        try:
            if kept is None:
                raise InvalidSignature
            _public_key(_bytes(kept.get("key"))).verify(signature, bound, ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            request.end("ended")
            logger.warning("Vault: a signature that is not the device's was refused")
            raise StepRefused("bad") from None
        return kept

    def _check_code(self, code: object, half: bytes | None):
        """Refuse a wrong code; the vault's private key for a right one."""
        record = self._record()
        locked = self._locked_for(record)
        if locked:
            raise StepRefused("locked", seconds=locked)
        if not _is_code(code):
            raise StepRefused("bad")
        record = self._one_more_wrong(record)
        try:
            if half is None:
                self._put(RECORD, record)
                return self._open_with(str(code), record)
            # The slow hash runs while the count is written; nobody hears whether
            # the code was right before the count is in the store.
            hashing = ThreadPoolExecutor(1, "vault-code")
            key = hashing.submit(_hash, str(code), _bytes(record.get("salt")), half)
            try:
                self._put(RECORD, record)
            finally:
                # Not counted, it answers at once: waiting would tell right bytes from wrong.
                hashing.shutdown(wait=False)
            return _unwrap(key.result()[1], record.get("lock"))
        except _Wrong:
            raise self._was_wrong(record) from None

    def _one_more_wrong(self, record: dict[str, Any]) -> dict[str, Any]:
        """The record with one more try in it, written before the try is checked: pulling
        the plug wins no free one."""
        wrong = int(record.get("wrong", 0)) + 1
        full = wrong % TRIES == 0
        lock = LOCKS_S[min(wrong // TRIES, len(LOCKS_S)) - 1] if full else 0
        return {**record, "wrong": wrong, "locked_at": self._clock(), "locked_for": lock}

    @staticmethod
    def _was_wrong(record: dict[str, Any]) -> StepRefused:
        wrong, lock = record["wrong"], record["locked_for"]
        logger.warning(f"Vault: a wrong code, {wrong} in a row")
        if lock:
            return StepRefused("locked", seconds=lock)
        return StepRefused("wrong", left=TRIES - wrong % TRIES)

    def _open_with(self, code: str, record: dict[str, Any]):
        salt = _bytes(record.get("salt"))
        # From before C341: a hash tells whether the code is right.
        check, key = _hash(code, salt, _bytes(record.get("pepper")))
        if not hmac.compare_digest(check, _bytes(record.get("hash"))):
            raise _Wrong
        if record.get("lock"):
            return _unwrap(key, record["lock"])
        # From before C335, when the values lay open. Kept before anything is
        # locked to it, whichever app this is.
        private = new_private()
        self._put(RECORD, {**record, "lock": _wrap(key, private)})
        logger.info("Vault: the secrets are locked by the code from now on")
        return private

    def _do(
        self,
        request: StepRequest,
        sealed: dict[str, Any],
        app_key: str | None,
        opened: Any,
        delivery: str,
    ) -> dict[str, Any]:
        if request.purpose == GIVE:
            value = self.vault.reveal(request.secret_id, opened.private)
            if delivery == ALOUD:
                request.value = value
            look_for_traces(value)
            return {"value": value} if app_key is None else seal_for(app_key, value, request.id)
        if request.purpose in (SETUP, CODE):
            self._set_code(sealed, opened, request.device, page=app_key is None)
        elif request.purpose == ENROL:
            raw = _bytes(sealed.get("device_key"))
            _public_key(raw)
            # The vault's page brings bytes of their own for it, the app its one share.
            own = sealed.get("finger") or sealed.get("new_share") or sealed.get("share")
            kept = {"alg": "p256-sha256", "key": _text(raw)}
            kept["lock"] = _wrap(_share(own), opened.private)
            if sealed.get("finger_word"):
                kept["word"] = _word(sealed["finger_word"])
            self._put(f"key:{request.device}", kept)
            record = self._record()
            devices = {*record.get("devices", []), request.device}
            self._put(RECORD, {**record, "devices": sorted(devices)})
        elif request.purpose == ADMIT:
            asking = self._asking()
            if asking is None or asking.id != request.secret_id:
                raise StepRefused("gone")
            if opened.half is None:
                raise StepRefused("device")
            self._admit(asking.share, asking.device, opened.half, asking.masked)
            asking.admitted = True
            self._new = None
        elif request.purpose == EDIT:
            self._edits[request.device] = time.monotonic() + EDIT_S
        elif request.purpose == UPDATE:
            self._confirmed = self._offered(request.secret_id)["sha256"]
            self._offer = None
        return {}

    # ---- a new version of the vault ---------------------------------------------

    def offer(
        self, version: str, commit: str, sha256: str, now: str = "", older: bool = False
    ) -> None:
        """Core has another version of the vault: the owner sees which, and the code confirms it.

        This version asks, never the new one, which would hear the code. Only the latest
        offer counts, and a yes is for the package with that SHA-256 alone.
        """
        with self._lock:
            self._offer = {
                "version": version,
                "commit": commit,
                "sha256": sha256,
                "now": now,
                "older": older,
            }
            self._confirmed = ""

    def confirmed(self, sha256: str) -> bool:
        """Whether the owner's code confirmed the package with this SHA-256."""
        return bool(sha256) and self._confirmed == sha256

    def _offered(self, sha256: str) -> dict[str, Any]:
        if self._offer is None or self._offer["sha256"] != sha256:
            raise StepRefused("gone")
        return self._offer

    def _set_code(
        self, given: dict[str, Any], opened: _Opened | None, device: str, *, page: bool
    ) -> None:
        code = given.get("new_code")
        if not _is_code(code) or too_simple(str(code)):
            raise StepRefused("weak")
        opened = opened or _Opened(new_private(), None)
        mine = _Mine.brought(given, page=page)
        # The mark first: a crash between the two leaves the vault closed.
        self.vault.mark_step(True)
        self._keep(str(code), opened.private, opened.half, mine, device, opened.used)
        self.vault.lock_to(_text(public_raw(opened.private)))

    # ---- what a proof opens, and what ends it ----------------------------------

    def may_edit(self, device: str) -> bool:
        """Whether `device` proved itself for changes in the last five minutes."""
        return self._edits.get(device, 0.0) > time.monotonic()

    def forget_device(self, device: str) -> bool:
        """A device was taken back: its key, its changes and its request go.

        Returns whether nothing of it is left in the store.
        """
        with self._lock:
            self._edits.pop(device, None)
            if self._request is not None and self._request.device == device:
                self._request.end("ended")
            if self._new is not None and self._new.device == device:
                self._new = None
            if not self._has_own_key(device):
                return True
            try:
                record = self._get(RECORD)
                if record is None:
                    return True
                changed = dict(record)
                if self._get(f"key:{device}") is not None:
                    self._drop(f"key:{device}")
                    changed["devices"] = [d for d in record.get("devices", []) if d != device]
                gone = [
                    name
                    for name in record.get("shares", [])
                    if (self._get(f"share:{name}") or {}).get("device") == device
                ]
                for name in gone:
                    self._drop(f"share:{name}")
                if gone:
                    changed["shares"] = [n for n in record["shares"] if n not in gone]
                if changed != record:
                    self._put(RECORD, changed)
            except (StepRefused, VaultError) as e:
                logger.warning(f"Vault: the key of a device taken back is still there ({e})")
                return False
            return True

    def drop_biometry(self, device: str) -> None:
        """This device no longer confirms by face or finger; the code still does."""
        with self._lock:
            if self._has_own_key(device) and self._get(f"key:{device}") is not None:
                self._drop(f"key:{device}")

    def erase(self) -> None:
        """Forget every secret, the code and every key: the way out of a lost code."""
        with self._lock:
            if self._request is not None:
                self._request.end("ended")
            self._edits.clear()
            self._new = None
            for secret in self.vault.list():
                self.vault.remove(secret.id)
            try:
                record = self._get(RECORD) or {}
            except StepRefused:
                record = {}
            devices = record.get("devices", [])
            for name in record.get("shares", []):
                self._drop(f"share:{name}")
            for device in devices:
                self._drop(f"key:{device}")
            self._drop(RECORD)
            self.vault.lock_to(None)
            self.vault.mark_step(False)
        logger.info("Vault: erased, with its code")
