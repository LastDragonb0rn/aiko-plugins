"""The vault without Aiko: a store in memory in place of the system's, the page's real `seal.js`
in Node, and the test as the carrier, which writes down everything that passes."""

import asyncio
import json
import shutil
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from loguru import logger

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent / "server"), str(HERE)]


class Store:
    """The system's credential store, in memory; `kept` is what a thief of it would have."""

    def __init__(self):
        self.kept: dict[tuple[str, str], str] = {}

    def get_password(self, service, name):
        return self.kept.get((service, name))

    def set_password(self, service, name, value):
        self.kept[service, name] = value

    def delete_password(self, service, name):
        del self.kept[service, name]


class Place:
    """`ctx.vault`, as Core gives it."""

    def __init__(self, home: Path):
        self.names = home / "vault.json"
        self.look_in = [home / "logs"]

    def serve(self, handler):
        self.handler = handler


class Aiko:
    """What the vault has of Core: its requests, and the way to its page."""

    def __init__(self, home: Path):
        self.home = home
        self.store = Store()
        self.passed: list[str] = []
        self.pages = []
        # One loop for the whole test, as a process has: `wait` and the page meet on it.
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.start()

    def start(self):
        """Start the vault; again is a restart: only the store and the files are left."""
        from aiko_vault import start

        self.place = Place(self.home)
        ctx = SimpleNamespace(vault=self.place, add_app=self._app)
        start(ctx, self.store)
        # It writes to the error stream alone; the tests want to read it.
        logger.add(self.passed.append, format="{level}: {message}", diagnose=False)

    def _app(self, _id, _title, _page, call):
        self.call = call

    def run(self, work):
        return asyncio.run_coroutine_threadsafe(work, self.loop).result(timeout=30)

    def core(self, op, **fields):
        """Core asks the vault."""
        request = {"op": op, **fields}
        answer = self.run(self.place.handler(request))
        self.passed += [json.dumps(request), json.dumps(answer)]
        return answer

    def page(self, device, **more):
        from vault_page_client import Page

        def carry(request):
            answer = self.run(self.call({**request, "from": page.sender}))
            self.passed += [json.dumps(request), json.dumps(answer)]
            return answer

        page = Page(None, device, **more)
        page.carry = carry
        self.pages.append(page)
        return page.connect()


@pytest.fixture
def aiko(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("the page's code needs Node")
    (tmp_path / "logs").mkdir()
    made = Aiko(tmp_path)
    yield made
    for page in made.pages:
        page.node.kill()
        page.node.wait()
    made.loop.call_soon_threadsafe(made.loop.stop)
    logger.remove()
