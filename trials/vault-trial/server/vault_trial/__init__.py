"""A trial of the open vault (Aiko's roadmap E41, step 1). Not the vault.

A page in the app's frame and this process talk in sealed messages; the closed
app and Core carry them and cannot read them. README.md says what it proves and
what it does not. Never type a real secret into it.
"""

import asyncio
import time
from pathlib import Path
from typing import Any

from aiko.sdk import PluginContext

from .box import Box
from .limits import report
from .seal import PROTOCOL, SealError, Session

HERE = Path(__file__).parent
TITLE = {"en": "Vault trial", "uk": "Проба сейфа", "ru": "Проба сейфа"}
#: A page that said hello has this long; one more page than this pushes out the oldest.
SESSION_S = 600.0
SESSIONS = 4


def page() -> str:
    """The page as one file. The two sources are readable as they are: nothing is built."""
    return (
        (HERE / "page.html")
        .read_text("utf-8")
        .replace("/*SEAL*/", (HERE / "seal.js").read_text("utf-8"))
    )


class Trial:
    def __init__(self, data_dir: Path) -> None:
        self.box = Box()
        self.data_dir = data_dir
        self._sessions: dict[str, tuple[float, Session]] = {}
        self._one = asyncio.Lock()

    async def call(self, request: dict[str, Any]) -> dict[str, Any]:
        """Everything Core can ask of this plugin: `hello` and `sealed`."""
        op = request.get("op")
        now = time.monotonic()
        live = {k: v for k, v in self._sessions.items() if now - v[0] < SESSION_S}
        self._sessions = live
        if op == "hello":
            for old in sorted(live, key=lambda k: live[k][0])[: max(0, len(live) - SESSIONS + 1)]:
                del live[old]
            session = Session()
            live[session.id] = (now, session)
            return {"protocol": PROTOCOL, "session": session.id, "key": session.key}
        if op == "sealed":
            # One at a time: two guesses side by side must be counted as two.
            async with self._one:
                return await self._sealed(request)
        return {"gone": True}

    async def _sealed(self, request: dict[str, Any]) -> dict[str, Any]:
        found = self._sessions.get(str(request.get("session") or ""))
        if found is None:
            return {"gone": True}
        session = found[1]
        try:
            number, message = session.open(request)
        except SealError:
            # Said to the carrier in the open, so it says nothing of why.
            return {"gone": True}
        if message.get("op") == "limits":
            answer = await asyncio.to_thread(report, self.data_dir)
        else:
            answer = await asyncio.to_thread(self.box.answer, message)
        return session.seal(number, answer)


def register(ctx: PluginContext) -> None:
    ctx.add_app("trial", TITLE, page(), Trial(Path(ctx.data_dir)).call)
