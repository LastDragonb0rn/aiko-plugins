"""The vault's page: what it may ask of this process, sealed on the whole way.

The page (`page.html`, `page.js`) and this process make a key of their own (`seal.py`);
Aiko's app and Core carry messages of one length and cannot read them. Core says only
whose device it is and whether the way to it is protected.

What the page may ask, all of it: `state`, `setup`, `edit`, `code`, `admit`, `update`, `ask_in`, `add`,
`change`, `remove`, `erase`; `knows` for bytes that the app kept before there was
this page; for a face or a finger `enrol`, `drop_key`, `to_sign` and `by_key`; and for a secret asked for in a conversation `give`, `shown` and
`cancel`. Only `give` answers with a value: of the one secret that waits, for a right code.
"""

import asyncio
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from aiko_vault.vault_step import ADMIT, ALOUD, CODE, EDIT, ENROL, SETUP, UPDATE, StepRefused

from .seal import PROTOCOL, SealError, Session
from .service import Service, told

HERE = Path(__file__).parent
TITLE = {"en": "Vault", "uk": "Сейф", "ru": "Сейф", "es": "Caja fuerte", "ja": "金庫"}
#: A page that says nothing for this long has to say hello again.
SESSION_S = 600.0
SESSIONS = 8


def page() -> str:
    """The page as one file; its sources are readable as they are, nothing is built."""
    html = (HERE / "page.html").read_text("utf-8")
    for mark, name in (("/*SEAL*/", "seal.js"), ("/*WORDS*/", "words.js"), ("/*PAGE*/", "page.js")):
        html = html.replace(mark, (HERE / name).read_text("utf-8"))
    return html


@dataclass
class _Talk:
    session: Session
    device: str
    #: The app on Core's own computer: only there the vault can be erased.
    here: bool
    #: This page's request to be let in, if it made one.
    asked: Any = None
    until: float = field(default_factory=lambda: time.monotonic() + SESSION_S)


class Pages:
    def __init__(self, service: Service):
        self.service = service
        self._talks: dict[str, _Talk] = {}
        # One message at a time: two guesses side by side are counted as two.
        self._one = asyncio.Lock()

    async def call(self, request: dict[str, Any]) -> dict[str, Any]:
        """Everything the page can send: `hello`, then `sealed`."""
        sender = request.get("from") or {}
        device = sender.get("device")
        if not isinstance(device, str) or sender.get("secure") is not True:
            # On an open way somebody in the middle could swap the keys.
            return {"insecure": True}
        now = time.monotonic()
        self._talks = {k: talk for k, talk in self._talks.items() if talk.until > now}
        if request.get("op") == "hello":
            while len(self._talks) >= SESSIONS:
                del self._talks[min(self._talks, key=lambda k: self._talks[k].until)]
            session = Session()
            self._talks[session.id] = _Talk(session, device, sender.get("here") is True)
            return {"protocol": PROTOCOL, "session": session.id, "key": session.key}
        async with self._one:
            talk = self._talks.get(str(request.get("session") or ""))
            if talk is None or talk.device != device:
                return {"gone": True}
            try:
                number, message = talk.session.open(request)
            except SealError:
                return {"gone": True}  # said in the open, so it says nothing of why
            talk.until = time.monotonic() + SESSION_S
            op = str(message.pop("op", ""))
            if op == "shown":
                self.service.shown(str(message.get("id")))
                answer = {"ok": None}
            elif op in OPERATIONS:
                names = sender.get("names") if isinstance(sender.get("names"), dict) else {}
                work = asyncio.to_thread(self._do, op, talk, names, message)
                answer = await told(op, work)
            else:
                answer = {"error": "the vault knows no such request", "unavailable": False}
            return talk.session.seal(number, answer)

    def _do(self, op: str, talk: _Talk, names: dict[str, str], given: dict[str, Any]) -> Any:
        if op == "state":
            return self._state(talk, names)
        return getattr(self, f"_{op}")(talk, **given)

    def _state(self, talk: _Talk, names: dict[str, str]) -> dict[str, Any]:
        vault, step = self.service.vault, self.service.step
        if not vault.available():
            return {"available": False}
        state = step.state(talk.device)
        asking = state.pop("asking")
        if asking is not None:
            asking = {
                "id": asking["id"],
                "name": str(names.get(asking["device"], "")),
                # The app on Core's computer keeps its bytes beside what they lock.
                "home": asking["device"] == "",
            }
        return {
            "available": True,
            **state,
            "asking": asking,
            "admitted": bool(talk.asked and talk.asked.admitted),
            "can_erase": talk.here,
            "secrets": self.service.names(),
            "request": self._request(talk),
        }

    def _request(self, talk: _Talk) -> dict[str, Any] | None:
        """The secret asked for in the conversation on this device, if one waits."""
        request = self.service.step.asked(talk.device)
        if request is None:
            return None
        names = {secret["id"]: secret["name"] for secret in self.service.names()}
        return {
            "id": request.id,
            "name": names.get(request.secret_id, ""),
            "aloud": request.delivery == ALOUD,
            "biometry_only": request.biometry_only,
            "seconds": request.for_app()["seconds"],
        }

    def _give(self, talk: _Talk, id: str, **given: Any) -> Any:
        return self.service.step.prove(str(id), given, device=talk.device)

    def _cancel(self, talk: _Talk, id: str) -> None:
        self.service.step.cancel(str(id), talk.device)

    def _prove(self, talk: _Talk, purpose: str, which: str = "", **given: Any) -> None:
        step = self.service.step
        request = step.begin(purpose, talk.device, secret_id=which)
        try:
            step.prove(request.id, given, device=talk.device)
        finally:
            request.end("ended")

    # `new`: what this device keeps from now on, in place of what it brought: `new_share` with its
    # `word`, and `new_finger` with its `finger_word` (`VaultStep.prove`).

    def _setup(self, talk: _Talk, new_code: str, share: str, word: str) -> None:
        self._prove(talk, SETUP, new_code=new_code, share=share, word=word)

    def _edit(self, talk: _Talk, code: str, share: str, **new: Any) -> None:
        self._prove(talk, EDIT, code=code, share=share, **new)

    def _code(self, talk: _Talk, code: str, new_code: str, share: str, **new: Any) -> None:
        self._prove(talk, CODE, code=code, new_code=new_code, share=share, **new)

    def _admit(self, talk: _Talk, which: str, code: str, share: str, **new: Any) -> None:
        self._prove(talk, ADMIT, which, code=code, share=share, **new)

    def _update(self, talk: _Talk, which: str, code: str, share: str, **new: Any) -> None:
        """The code confirms the new version of the vault whose SHA-256 is `which`."""
        self._prove(talk, UPDATE, which, code=code, share=share, **new)

    def _knows(self, talk: _Talk, share: str) -> bool:
        return self.service.step.knows(share)

    def _ask_in(self, talk: _Talk, share: str) -> None:
        talk.asked = self.service.step.ask_in(share, talk.device)

    # A face or a finger: the app's shell signs what `to_sign` gives, `by_key` brings it.

    def _enrol(
        self, talk: _Talk, code: str, share: str, device_key: str, finger: str, **new: Any
    ) -> None:
        given = {"code": code, "share": share, "device_key": device_key, "finger": finger}
        self._prove(talk, ENROL, **given, **new)

    def _drop_key(self, talk: _Talk) -> None:
        self.service.step.drop_biometry(talk.device)

    def _to_sign(
        self, talk: _Talk, id: str = "", purpose: str = "", quiet: bool = False
    ) -> dict[str, str]:
        """For the secret `id` that waits, or for `edit` or `code`, which begin to wait here."""
        step = self.service.step
        if not id:
            if purpose not in (EDIT, CODE):
                raise StepRefused("bad")
            id = step.begin(purpose, talk.device).id
        return {"id": id, "bytes": step.to_sign(id, talk.device, quiet=quiet is True)}

    def _by_key(self, talk: _Talk, id: str, **given: Any) -> Any:
        return self.service.step.prove(str(id), given, device=talk.device)

    def _add(self, talk: _Talk, name: str, value: str) -> None:
        if not self.service.step.ready():
            raise StepRefused("unset")
        self.service.vault.add(str(name), str(value))

    def _editing(self, talk: _Talk) -> None:
        if not self.service.step.may_edit(talk.device):
            raise StepRefused("edit")

    def _change(self, talk: _Talk, id: str, value: str) -> None:
        self._editing(talk)
        self.service.vault.change(str(id), value=str(value))

    def _remove(self, talk: _Talk, id: str) -> None:
        self._editing(talk)
        self.service.vault.remove(str(id))

    def _erase(self, talk: _Talk) -> None:
        if not talk.here:
            raise StepRefused("device")
        self.service.step.erase()


#: The operations by name; nothing else can be asked for.
OPERATIONS = frozenset(
    "state setup edit code admit update ask_in knows add change remove erase give cancel enrol "
    "drop_key to_sign by_key".split()
)
