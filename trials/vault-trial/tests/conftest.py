"""The page (its real seal.js, in Node) and a carrier between it and the plugin that writes down all it sees."""

import asyncio
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "server"))


class Page:
    """Every message passes `carrier`, the closed side's place; `seen` is all it could write down."""

    def __init__(self, answer):
        self.answer = answer
        self.seen: list[str] = []
        self.node = subprocess.Popen(
            ["node", str(HERE / "page.mjs")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        )

    def _write(self, message) -> None:
        self.node.stdin.write(json.dumps(message) + "\n")
        self.node.stdin.flush()

    def __call__(self, what, **given):
        self._write({"do": what, **given})
        while True:
            line = self.node.stdout.readline()
            assert line, "the page's Node process ended"
            said = json.loads(line)
            if "call" not in said:
                if "failed" in said:
                    raise RuntimeError(said["failed"])
                return said["done"]
            answer = self.answer(said["call"])
            self.seen += [json.dumps(said["call"]), json.dumps(answer)]
            self._write(answer)

    def ask(self, **message):
        return self("ask", message=message)


@pytest.fixture
def loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def pages():
    if shutil.which("node") is None:
        pytest.skip("needs Node")
    made: list[Page] = []

    def make(answer) -> Page:
        made.append(Page(answer))
        return made[-1]

    yield make
    for page in made:
        page.node.kill()
        page.node.wait()
