"""Wikipedia lookups: the article's opening, from the language asked for."""

import httpx
from pipecat.services.llm_service import FunctionCallParams
from pydantic import Field

from aiko.sdk import PluginConfig, PluginContext, live

LANGUAGES = ("ru", "uk", "en")
MAX_CHARS = 1500
# Wikipedia asks automated clients to name themselves.
HEADERS = {"User-Agent": "Aiko-wikipedia-plugin/1.0 (personal assistant)"}


class Config(PluginConfig):
    """Settings, filled from `plugins.wikipedia` in the profile."""

    # The Wikipedia she reads when the person does not ask for another.
    language: str = live(Field("ru", pattern="^(ru|uk|en)$"))


async def lookup(query: str, language: str, client: httpx.AsyncClient) -> dict:
    """The best matching article's title, opening and address, or an error."""
    base = f"https://{language}.wikipedia.org"
    found = await client.get(f"{base}/w/rest.php/v1/search/page", params={"q": query, "limit": 1})
    found.raise_for_status()
    pages = found.json().get("pages") or []
    if not pages:
        return {"error": "nothing found", "query": query, "language": language}
    key = pages[0]["key"]
    summary = await client.get(f"{base}/api/rest_v1/page/summary/{key}")
    summary.raise_for_status()
    data = summary.json()
    text = (data.get("extract") or "").strip()
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS].rsplit(" ", 1)[0] + "…"
    return {
        "title": data.get("title") or pages[0].get("title"),
        "text": text,
        "url": ((data.get("content_urls") or {}).get("desktop") or {}).get("page", ""),
        "language": language,
    }


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""

    async def wikipedia(params: FunctionCallParams, query: str, language: str = ""):
        """Look a subject up on Wikipedia and read the start of its article.

        Args:
            query: What to look up: a name, a place, a thing, an event.
            language: "ru", "uk" or "en"; leave empty for the usual one.
        """
        config = ctx.config
        assert isinstance(config, Config)
        lang = language if language in LANGUAGES else config.language
        try:
            async with httpx.AsyncClient(timeout=15.0, headers=HEADERS) as client:
                result = await lookup(query, lang, client)
        except (httpx.HTTPError, ValueError, KeyError) as e:
            ctx.log.warning(f"Wikipedia: {query!r} failed: {e}")
            result = {"error": "Wikipedia did not answer", "query": query}
        await params.result_callback(result)

    ctx.add_tool(wikipedia)
