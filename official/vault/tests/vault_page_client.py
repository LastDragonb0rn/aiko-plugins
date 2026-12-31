"""The vault's page without a browser: its real `seal.js` in Node, the test as the carrier."""

import asyncio
import base64
import json
import secrets
import subprocess
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

TABLET, PHONE = "dev-tablet", "dev-phone"


class Refused(Exception):
    def __init__(self, answer):
        super().__init__(str(answer))
        self.reason = answer.get("refused")
        self.answer = answer


class Page:
    """One open page on `device`, as `page.js` uses `seal.js`; `app()` is the plugin's app now."""

    def __init__(self, app, device=TABLET, *, secure=True, here=False):
        self.app = app
        self.sender = {"owner": True, "here": here, "device": device, "secure": secure}
        self.sender["names"] = {TABLET: "Tablet", PHONE: "Phone"}
        self.carried: list[dict] = []
        self.kept = self.next = self.fresh = ""
        self.node = subprocess.Popen(
            ["node", str(Path(__file__).with_name("vault_page.mjs"))],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
        )  # fmt: skip

    def _do(self, what, **given):
        self._write({"do": what, **given})
        while True:
            assert self.node.stdout is not None
            said = json.loads(self.node.stdout.readline())
            if "call" not in said:
                if "failed" in said:
                    raise RuntimeError(said["failed"])
                return said["done"]
            answer = self.carry(said["call"])
            self._write(answer)

    def _write(self, message):
        assert self.node.stdin is not None
        self.node.stdin.write(json.dumps(message) + "\n")
        self.node.stdin.flush()

    def carry(self, request):
        answer = asyncio.run(self.app().call({**request, "from": self.sender}))
        self.carried += [request, answer]
        return answer

    def connect(self):
        self._do("connect")
        return self

    def ask(self, op, **given):
        answer = self._do("ask", message={"op": op, **given})
        if "ok" not in answer:
            raise Refused(answer)
        return answer["ok"]

    def state(self):
        return self.ask("state")

    def masked(self, code):
        """New bytes, masked by `code` and written down before they are sent."""
        share, word = self._do("share"), secrets.token_hex(6)
        self.next = f"{word}.{self._do('mask', share=share, code=code)}"
        return {"new_share": share, "word": word}

    def own(self):
        """What it wrote down and the vault still takes, or nothing."""
        words = self.state()["words"]
        found = [kept for kept in (self.kept, self.next) if kept.split(".")[0] in words]
        return found[0].split(".", 1)[1] if found else ""

    def own_kept(self):
        """What it wrote down last, with no question to the vault."""
        return self.kept.split(".", 1)[1]

    def settle(self):
        if self.next.split(".")[0] in self.state()["words"]:
            self.kept, self.next = self.next, ""
            self.fresh = ""

    def share(self, code):
        return self.fresh or self._do("unmask", kept=self.kept.split(".", 1)[1], code=code)

    def set_up(self, code):
        new = self.masked(code)
        self.ask("setup", new_code=code, share=new["new_share"], word=new["word"])
        self.settle()

    def prove(self, op, code, **more):
        share = self.share(code)
        if self.fresh or op == "code":
            more |= self.masked(more.get("new_code", code))
        self.ask(op, code=code, share=share, **more)
        self.settle()

    def give(self, code, **more):
        """What the page does for a secret asked for in the conversation: its value."""
        share = self.share(code)
        asked = self.state()["request"]
        if self.fresh:
            more |= self.masked(code)
        value = self.ask(
            "give", id=asked["id"] if asked else "none", code=code, share=share, **more
        )["value"]
        self.settle()
        return value

    def turn_key_on(self, code):
        """The key a face or a finger opens on this device, as the app's shell makes it."""
        self.key = ec.generate_private_key(ec.SECP256R1())
        raw = self.key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        self.finger = self._do("share")
        self.prove("enrol", code, device_key=base64.b64encode(raw).decode(), finger=self.finger)

    def by_key(self, *, key=None, finger=None, quiet=False, to_sign=None, **what):
        """Sign what the vault gives for `what` (`id=` or `purpose=`) and bring it."""
        found = self.ask(
            "to_sign", quiet=quiet, **{k: what.pop(k) for k in ("id", "purpose") if k in what}
        )
        data = (key or self.key).sign(
            base64.b64decode(to_sign or found["bytes"]), ec.ECDSA(hashes.SHA256())
        )
        return self.ask(
            "by_key", id=found["id"], quiet=quiet, finger=finger or self.finger,
            signature=base64.b64encode(data).decode(), **what,
        )  # fmt: skip

    def ask_in(self):
        self.fresh = self._do("share")
        self.ask("ask_in", share=self.fresh)
