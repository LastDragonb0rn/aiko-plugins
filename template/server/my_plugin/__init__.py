"""A starter plugin: one tool she can call and one setting.

Ask her «расскажи факт про число 7» and she calls `number_fact`. Everything
a plugin can add (sensors, tiles, command steps, app pages, jobs, ...) is in
the SDK reference, PLUGINS.md beside the aiko-sdk package.
"""

from pipecat.services.llm_service import FunctionCallParams
from pydantic import Field

from aiko.sdk import PluginConfig, PluginContext, live


class Config(PluginConfig):
    """Settings, filled from `plugins.my-plugin` in the profile or the app."""

    # A live setting changes at once, without a restart.
    shout: bool = live(Field(False, description="Say the fact in capitals"))


def fact_about(number: int) -> str:
    """Plain logic: keep it apart from the SDK so a test can call it directly."""
    kind = "even" if number % 2 == 0 else "odd"
    return f"{number} is {kind}, and {number} squared is {number * number}."


def register(ctx: PluginContext) -> None:
    """Called once when Aiko loads the plugin (the entry in plugin.toml)."""
    told = 0

    async def number_fact(params: FunctionCallParams, number: int):
        """Tell a short fact about a whole number.

        Args:
            number: The number to tell about, e.g. 7.
        """
        nonlocal told
        told += 1
        fact = fact_about(number)
        config = ctx.config
        if isinstance(config, Config) and config.shout:
            fact = fact.upper()
        # She reads this result and says it in her own words.
        await params.result_callback({"fact": fact, "facts_told": told})

    ctx.add_tool(number_fact)
