"""One made-up secret under a code and a device's own bytes, in memory only.

It stands for the vault, so that the messages have something real to carry. It is
not the vault: nothing is written anywhere, and a restart forgets it.
"""

import hashlib
import hmac
import os
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .seal import SealError, unb64

#: Wrong codes before the box is shut until it is emptied.
TRIES = 5


class Box:
    def __init__(self) -> None:
        self._salt = b""
        self._locked = b""
        self._wrong = 0

    def _key(self, code: str, share: bytes) -> AESGCM:
        # The code alone is guessed in a day; with 32 bytes of a device it is not.
        slow = Scrypt(salt=self._salt, length=32, n=2**15, r=8, p=1).derive(code.encode("utf-8"))
        return AESGCM(hmac.new(share, slow, hashlib.sha256).digest())

    def answer(self, message: dict[str, Any]) -> dict[str, Any]:
        """What the page asked, once its seal is open."""
        op = message.get("op")
        if op == "setup":
            return self._setup(message)
        if op == "open":
            return self._open(message)
        if op == "forget":
            self.__init__()
            return {"ok": True}
        return {"ok": False, "reason": "unknown"}

    @staticmethod
    def _proof(message: dict[str, Any]) -> tuple[str, bytes] | None:
        code = str(message.get("code") or "")
        try:
            share = unb64(message.get("share"))
        except SealError:
            return None
        return (code, share) if len(code) == 6 and code.isdecimal() and len(share) == 32 else None

    def _setup(self, message: dict[str, Any]) -> dict[str, Any]:
        proof, value = self._proof(message), str(message.get("value") or "")
        if self._locked:
            return {"ok": False, "reason": "full"}
        if proof is None or not value or len(value) > 200:
            return {"ok": False, "reason": "bad"}
        self._salt = os.urandom(16)
        self._locked = self._key(*proof).encrypt(bytes(12), value.encode("utf-8"), None)
        return {"ok": True}

    def _open(self, message: dict[str, Any]) -> dict[str, Any]:
        proof = self._proof(message)
        if not self._locked:
            return {"ok": False, "reason": "empty"}
        if proof is None:
            return {"ok": False, "reason": "bad"}
        if self._wrong >= TRIES:
            return {"ok": False, "reason": "locked"}
        # Counted before it is tried: a process stopped half way has counted it.
        self._wrong += 1
        try:
            value = self._key(*proof).decrypt(bytes(12), self._locked, None)
        except InvalidTag:
            return {"ok": False, "reason": "wrong", "left": TRIES - self._wrong}
        self._wrong = 0
        return {"ok": True, "value": value.decode("utf-8")}
