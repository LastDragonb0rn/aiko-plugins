"""The Wikipedia plugin: the start of the best article, in the asked language."""

import asyncio
import importlib.util
from pathlib import Path

import httpx

_spec = importlib.util.spec_from_file_location(
    "official_wikipedia",
    Path(__file__).resolve().parents[1] / "server" / "wikipedia" / "__init__.py",
)
wikipedia = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wikipedia)


def test_wikipedia_reads_the_start_of_the_best_article():


    def answer(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "ru.wikipedia.org"
        if request.url.path.endswith("/search/page"):
            return httpx.Response(200, json={"pages": [{"key": "Киев", "title": "Киев"}]})
        return httpx.Response(
            200,
            json={
                "title": "Киев",
                "extract": "Столица Украины.",
                "content_urls": {"desktop": {"page": "https://ru.wikipedia.org/wiki/Киев"}},
            },
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as http:
            return await wikipedia.lookup("Киев", "ru", http)

    assert asyncio.run(run()) == {
        "title": "Киев",
        "text": "Столица Украины.",
        "url": "https://ru.wikipedia.org/wiki/Киев",
        "language": "ru",
    }


