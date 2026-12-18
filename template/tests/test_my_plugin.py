"""Tests run with the public SDK only: `pip install aiko-sdk pytest`, then `pytest`."""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

# The plugin's code lives in server/, the way Aiko loads it.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

import my_plugin  # noqa: E402
from aiko.sdk import PluginContext  # noqa: E402


def call(tool, **args):
    """Run a tool the way Aiko does and return what it answered."""
    answers = []

    async def result_callback(result):
        answers.append(result)

    asyncio.run(tool(SimpleNamespace(result_callback=result_callback), **args))
    return answers[0]


def test_the_fact_is_right():
    assert my_plugin.fact_about(7) == "7 is odd, and 7 squared is 49."


def test_register_adds_the_tool_and_it_counts():
    ctx = PluginContext(plugin_id="my-plugin", config=my_plugin.Config())
    my_plugin.register(ctx)
    tool = next(t for t in ctx.tools if t.__name__ == "number_fact")
    assert call(tool, number=4) == {"fact": "4 is even, and 4 squared is 16.", "facts_told": 1}
    assert call(tool, number=3)["facts_told"] == 2


def test_the_live_setting_is_read_on_each_call():
    ctx = PluginContext(plugin_id="my-plugin", config=my_plugin.Config(shout=True))
    my_plugin.register(ctx)
    tool = next(t for t in ctx.tools if t.__name__ == "number_fact")
    assert call(tool, number=2)["fact"] == "2 IS EVEN, AND 2 SQUARED IS 4."

