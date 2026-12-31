"""Her vault: secrets she can say to her owner but never knows.

The owner types a secret (a door code, a card PIN) by hand in the app. Its
value goes to the operating system's credential store (Windows Credential
Manager, the macOS Keychain, the Secret Service), under a service of its own,
`aiko-vault`, so nothing that reads her other keys can list it. Only the
secret's name and id are kept in `~/.aiko/vault.json`.

The value there is locked (`lock_value`): only the vault's private key opens
it, and that key is itself locked by the owner's code or by what an enrolled
device keeps (`vault_step.py`). A program that reads the credential
store as the same user gets nothing it can use at once.

There is no fallback: where no credential store is usable, the vault is
off. A plain file would put the value on the disk in the open, where
backups, sync tools and other programs read it.

Where the value may go, and where it never does:

- it is read only by `reveal`, called once the owner confirmed on their device
  (`vault_step.py`), which seals it to that device's app and, if asked
  aloud, hands it to Core's own speaker; never to the
  brain or a plugin;
- it crosses the network only sealed (`seal_for`, `unseal`);
- only a conversation opened by an app that proved itself to the hub gets
  the vault;
- every value written or read is told to `on_value`: Core takes it out of every
  log line from then on;
- nothing in this module logs a value, a repr of one, or an exception that
  could carry one.

This file, `vault_step.py`, `vault_names.py` and `vault_traces.py` are the vault's open
code, so they import nothing of Core's.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets as _random
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from loguru import logger

from aiko_vault import vault_names

SERVICE = "aiko-vault"
# A name the owner reads and says: «код домофона».
MAX_NAME = 60
# A value she can say in one breath, or show; never a single character
# (log scrubbing could not take one out of a line without wrecking it).
MIN_VALUE = 2
MAX_VALUE = 200
MAX_SECRETS = 100
# In the credential store beside the values: the key new ones are locked to.
LOCK = "lock"
LOCKED = "aiko-locked-1:"
LOCK_INFO = b"aiko-vault-lock-1"


class VaultError(RuntimeError):
    """What the owner is told; never carries a value."""


class VaultUnavailable(VaultError):
    """No operating system credential store: the vault stays off."""


@dataclass(frozen=True)
class Secret:
    """A secret as everyone but the speaker sees it: no value."""

    id: str
    name: str
    created: float

    def as_dict(self) -> dict:
        return asdict(self)


# The OS stores the vault trusts, by module and class. Anything else (a
# plain-text or "encrypted file" backend from keyrings.alt, a chainer
# holding one) is refused: the value would end up in a file in the open.
TRUSTED_STORES = frozenset(
    {
        ("keyring.backends.Windows", "WinVaultKeyring"),
        ("keyring.backends.macOS", "Keyring"),
        ("keyring.backends.SecretService", "Keyring"),
        ("keyring.backends.libsecret", "Keyring"),
    }
)


def _trusted(backend) -> bool:
    kind = type(backend)
    return (kind.__module__, kind.__name__) in TRUSTED_STORES


def _keyring():
    """A fresh instance of a trusted OS credential store, or None.

    A fresh instance, so the Windows persistence set here (this machine
    only, never roaming with a domain profile) touches no other key.
    """
    try:
        import keyring
    except ImportError:
        return None
    backend = keyring.get_keyring()
    candidates = [backend, *getattr(backend, "backends", [])]
    for candidate in candidates:
        if not _trusted(candidate) or getattr(candidate, "priority", 1) <= 0:
            continue
        try:
            store = type(candidate)()
        except Exception:  # noqa: BLE001 - an unusable store is no store
            continue
        if type(store).__name__ == "WinVaultKeyring":
            store.persist = "local machine"
        return store
    return None


def write_over(store, service: str, name: str, value: str) -> None:
    """Write an entry so that its earlier value is left nowhere.

    Keyring on Windows first copies what the service's own entry holds into a
    second one, `name@service`, and never touches that copy again: after one
    write the old value is still there, in the open if it was. The second write
    puts the new value over it. Not deleted first: a power cut would lose it.
    """
    store.set_password(service, name, value)
    store.set_password(service, name, value)


def _not_found(error: BaseException) -> bool:
    try:
        from keyring.errors import PasswordDeleteError
    except ImportError:
        return False
    return isinstance(error, PasswordDeleteError)


def core_mark(home: Path) -> str:
    """ "" for the Core in the usual folder, else what sets its entries apart in the store.

    Another Core of the same user (develop beside prod) gets names of its own,
    made from the whole path: with one name for both, a code set, mistyped or
    erased in one would be set, locked or erased in the other. The name comes
    from where the folder is, never from a file in it, so nobody can edit their
    way to "no code yet".
    """
    home = home.expanduser().resolve()
    if home == (Path.home() / ".aiko").resolve():
        return ""
    return "@" + hashlib.sha256(os.path.normcase(home).encode()).hexdigest()[:12]


#: Told of every value as soon as it is here, before anything is done with it: Core hides
#: them from its log.
on_value: list[Callable[[str], None]] = []


def seen(value: str) -> None:
    """A value, or a code, is in this process from now on."""
    for tell in on_value:
        tell(value)


def _clean_name(name: str) -> str:
    name = " ".join(str(name or "").split())
    if not name:
        raise VaultError("a secret needs a name")
    if len(name) > MAX_NAME:
        raise VaultError(f"a name is at most {MAX_NAME} characters")
    return name


def _clean_value(value: str) -> str:
    value = str(value or "").strip()
    if not value:
        raise VaultError("a secret needs a value")
    if len(value) < MIN_VALUE:
        raise VaultError(f"a value is at least {MIN_VALUE} characters")
    if len(value) > MAX_VALUE:
        raise VaultError(f"a value is at most {MAX_VALUE} characters")
    if any(ord(c) < 32 for c in value):
        raise VaultError("a value is one line of text")
    return value


class Vault:
    """The secrets' names in a file, their values in the OS credential store."""

    def __init__(self, path: Path | Callable[[], Path], store=None):
        self._path = path
        self._store = store
        self._lock = threading.Lock()
        # The entries were written over since this process started (`lock_to`).
        self._rewritten = False

    @property
    def path(self) -> Path:
        return self._path() if callable(self._path) else self._path

    def backend(self):
        store = self._store if self._store is not None else _keyring()
        if store is None:
            raise VaultUnavailable(
                "the vault needs the system's credential store, and this computer has none"
            )
        return store

    def available(self) -> bool:
        try:
            self.backend()
        except VaultUnavailable:
            return False
        return True

    def _file(self, *, whole: bool = False) -> dict:
        """The list's file; `whole`: raise for one that cannot be understood."""
        data: object = None
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except ValueError:
            pass
        if isinstance(data, dict):
            return data
        if whole:
            raise VaultError("the list of secrets is unreadable")
        logger.warning("Vault: the list of secrets is unreadable; showing none")
        return {}

    def step_set(self, *, whole: bool = False) -> bool:
        """Whether the file says a vault code was set (`aiko_vault/vault_step.py`).

        `whole`: raise for a file that cannot be understood, where a «no» would open something.
        """
        with self._lock:
            return bool(self._file(whole=whole).get("step"))

    def mark_step(self, on: bool) -> None:
        """Write down that a vault code is set, or no longer is."""
        with self._lock:
            self._write(self._read(), step=on)

    def _read(self) -> list[Secret]:
        data = self._file()
        return [
            Secret(id=str(s["id"]), name=str(s["name"]), created=float(s.get("created", 0)))
            for s in data.get("secrets", [])
            if isinstance(s, dict) and s.get("id") and s.get("name")
        ]

    def _write(self, items: list[Secret], step: bool | None = None) -> None:
        # Never over a list that cannot be read: it would lose every name. An erased vault may.
        now = self._file(whole=step is not False)
        step = bool(now.get("step")) if step is None else step
        if not self.path.parent.is_dir():
            self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {"secrets": [s.as_dict() for s in items], "step": step},
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
        tmp.replace(self.path)

    def list(self) -> list[Secret]:
        """Every secret, by name; values are never listed."""
        with self._lock:
            return self._read()

    def known(self) -> list[Secret]:
        """The same names, for a check on every turn of a conversation."""
        return self.list()

    def add(self, name: str, value: str) -> Secret:
        """Keep a new secret; its value goes only to the credential store."""
        store = self.backend()
        name, value = _clean_name(name), _clean_value(value)
        seen(value)
        with self._lock:
            items = self._read()
            if len(items) >= MAX_SECRETS:
                raise VaultError(f"the vault holds at most {MAX_SECRETS} secrets")
            if any(s.name.lower() == name.lower() for s in items):
                raise VaultError("a secret with this name is already there")
            secret = Secret(id=_random.token_hex(8), name=name, created=time.time())
            try:
                self._put(store, secret.id, self._locked(store, secret.id, value))
            except Exception:  # noqa: BLE001 - the store's error may quote what it was given
                raise VaultError("the system's credential store refused the secret") from None
            self._write([*items, secret])
        logger.info(f"Vault: secret {secret.id} added")
        return secret

    def change(
        self, secret_id: str, *, name: str | None = None, value: str | None = None
    ) -> Secret:
        """Rename a secret, or give it a new value."""
        store = self.backend()
        with self._lock:
            items = self._read()
            found = next((s for s in items if s.id == secret_id), None)
            if found is None:
                raise VaultError("no such secret")
            if name is not None:
                name = _clean_name(name)
                if any(s.name.lower() == name.lower() and s.id != secret_id for s in items):
                    raise VaultError("a secret with this name is already there")
                found = Secret(id=found.id, name=name, created=found.created)
            if value is not None:
                value = _clean_value(value)
                seen(value)
                try:
                    self._put(store, secret_id, self._locked(store, secret_id, value))
                except Exception:  # noqa: BLE001
                    raise VaultError("the system's credential store refused the secret") from None
            self._write([found if s.id == secret_id else s for s in items])
        logger.info(f"Vault: secret {secret_id} changed")
        return found

    def remove(self, secret_id: str) -> None:
        """Forget a secret, its value first."""
        store = self.backend()
        with self._lock:
            items = self._read()
            if not any(s.id == secret_id for s in items):
                raise VaultError("no such secret")
            try:
                self._drop(store, secret_id)
            except Exception as e:  # noqa: BLE001 - the store's error may quote the value
                # Already gone from the store is fine; anything else would
                # leave the value there while the owner thinks it is deleted.
                if not _not_found(e):
                    raise VaultError(
                        "the system's credential store could not delete the secret"
                    ) from None
            self._write([s for s in items if s.id != secret_id])
        logger.info(f"Vault: secret {secret_id} removed")

    def find(self, asked: str) -> Secret | None:
        """The secret the owner named in their own words; None rather than another one."""
        items = self.list()
        index = vault_names.best(asked, [secret.name for secret in items])
        return None if index is None else items[index]

    @property
    def service(self) -> str:
        """The store's name for this Core's values, apart from another Core's.

        With one name for both, keyring on Windows renames the other Core's
        newest entry whenever this one writes.
        """
        return SERVICE + core_mark(self.path.parent)

    def _get(self, store, name: str) -> str | None:
        """An entry of this Core's; one kept under the shared name before C338 is found too."""
        value = store.get_password(self.service, name)
        if value is None and self.service != SERVICE:
            value = store.get_password(SERVICE, name)
        return value

    def _put(self, store, name: str, value: str) -> None:
        write_over(store, self.service, name, value)
        if self.service != SERVICE and store.get_password(SERVICE, name) is not None:
            store.delete_password(SERVICE, name)

    def _drop(self, store, name: str) -> None:
        for service in dict.fromkeys((self.service, SERVICE)):
            if store.get_password(service, name) is not None:
                store.delete_password(service, name)

    def mark(self) -> str:
        """A word that tells this vault from another one, or ""; the same until it is erased."""
        public = self._get(self.backend(), self._lock_name)
        return hashlib.sha256(public.encode()).hexdigest()[:12] if public else ""

    @property
    def _lock_name(self) -> str:
        return LOCK + core_mark(self.path.parent)

    def _locked(self, store, secret_id: str, value: str) -> str:
        """`value` as it is kept: locked once there is a key to lock it to."""
        public = self._get(store, self._lock_name)
        if not public and self._file().get("step"):
            # Setting the code stopped halfway; the next right code ends it.
            raise VaultError("the vault has a code and no lock")
        return lock_value(public, value, secret_id) if public else value

    def lock_to(self, public: str | None) -> None:
        """Lock every value to `public` from now on, those kept open before too; None: forget it.

        The first time in a process every entry is written once more, which
        clears the copies that a version before C340 left beside them.
        """
        store = self.backend()
        with self._lock:
            try:
                if public is None:
                    self._drop(store, self._lock_name)
                    return
                if self._get(store, self._lock_name) != public or not self._rewritten:
                    self._put(store, self._lock_name, public)
                for secret in self._read():
                    value = self._get(store, secret.id) or ""
                    if value and not value.startswith(LOCKED):
                        self._put(store, secret.id, lock_value(public, value, secret.id))
                    elif value and not self._rewritten:
                        self._put(store, secret.id, value)
                self._rewritten = True
            except Exception:  # noqa: BLE001 - the store's error may quote what it was given
                raise VaultError("the system's credential store refused to lock a secret") from None

    def reveal(self, secret_id: str, private=None) -> str:
        """The value, opened by the vault's `private` key. Registered for redaction at once."""
        store = self.backend()
        try:
            value = self._get(store, secret_id) or ""
        except Exception:  # noqa: BLE001
            raise VaultError("the system's credential store could not be read") from None
        if not value:
            raise VaultError("the value of this secret is gone from the credential store")
        if value.startswith(LOCKED):
            if private is None:
                raise VaultError("the secret is locked")
            value = unlock_value(private, value, secret_id)
        seen(value)
        return value


# ---- the value on its way to the owner's app ---------------------------------------------

# The app does not get the value in the conversation's own messages, which
# pipeline observers (a debugger) can see: it proves its owner at the hub
# (`aiko_vault/vault_step.py`) with a key made just then, and the answer is
# sealed to that key (ECDH P-256, HKDF-SHA256, AES-256-GCM). The same seal
# carries a value the owner types in, to the hub.
SEAL_TTL_S = 60.0
SEAL_INFO = b"aiko-vault-1"
_seal_lock = threading.Lock()
_seal_keys: dict[str, tuple[object, float]] = {}


def _b64(data: bytes) -> str:
    import base64

    return base64.b64encode(data).decode()


def _unb64(text: str) -> bytes:
    import base64

    try:
        return base64.b64decode(str(text), validate=True)
    except ValueError:
        raise VaultError("the sealed message is malformed") from None


def shared_key(private, peer_raw: bytes, info: bytes = SEAL_INFO) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    try:
        peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), peer_raw)
    except ValueError:
        raise VaultError("the app's key is not a P-256 public key") from None
    shared = private.exchange(ec.ECDH(), peer)
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(shared)


def new_private():
    from cryptography.hazmat.primitives.asymmetric import ec

    return ec.generate_private_key(ec.SECP256R1())


def public_raw(private) -> bytes:
    from cryptography.hazmat.primitives import serialization

    return private.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )


def lock_value(public: str, value: str, label: str) -> str:
    """`value` that only the private half of `public` opens; short enough for Windows' store."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    once = new_private()
    point = once.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.CompressedPoint
    )
    iv = _random.token_bytes(12)
    key = shared_key(once, _unb64(public), LOCK_INFO)
    return LOCKED + _b64(point + iv + AESGCM(key).encrypt(iv, value.encode(), label.encode()))


def unlock_value(private, locked: str, label: str) -> str:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    data = _unb64(locked.removeprefix(LOCKED))
    try:
        key = shared_key(private, data[:33], LOCK_INFO)
        return AESGCM(key).decrypt(data[33:45], data[45:], label.encode()).decode()
    except (InvalidTag, ValueError):
        raise VaultError("the secret could not be opened") from None


def seal_for(app_key: str, value: str, label: str) -> dict:
    """`value` sealed to the app's public key (raw P-256, base64); `label` is bound in."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    private = new_private()
    key = shared_key(private, _unb64(app_key))
    iv = _random.token_bytes(12)
    data = AESGCM(key).encrypt(iv, value.encode(), label.encode())
    return {"key": _b64(public_raw(private)), "iv": _b64(iv), "data": _b64(data)}


def seal_key() -> dict:
    """A one-time key the app seals a typed value to: `{"id", "key"}`."""
    private = new_private()
    key_id = _random.token_urlsafe(12)
    now = time.monotonic()
    with _seal_lock:
        for k, (_, until) in list(_seal_keys.items()):
            if until < now:
                del _seal_keys[k]
        if len(_seal_keys) > 50:
            raise VaultError("too many values are being sent")
        _seal_keys[key_id] = (private, now + SEAL_TTL_S)
    return {"id": key_id, "key": _b64(public_raw(private))}


def unseal(sealed: object) -> str:
    """The value inside a sealed message from the app (`{"id", "key", "iv", "data"}`)."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if not isinstance(sealed, dict):
        raise VaultError("the value must come sealed")
    key_id = str(sealed.get("id", ""))
    with _seal_lock:
        held = _seal_keys.pop(key_id, None)
    if held is None or held[1] < time.monotonic():
        raise VaultError("the sealing key ran out; try again")
    key = shared_key(held[0], _unb64(str(sealed.get("key", ""))))
    try:
        plain = AESGCM(key).decrypt(
            _unb64(str(sealed.get("iv", ""))), _unb64(str(sealed.get("data", ""))), key_id.encode()
        )
    except (InvalidTag, ValueError):
        raise VaultError("the sealed value could not be opened") from None
    try:
        return plain.decode()
    except UnicodeDecodeError:
        raise VaultError("the sealed value is not text") from None
