"""The dice plugin: a tile, a command step and a trigger (desktop cases P7, P8)."""

import asyncio
import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "official_dice", Path(__file__).resolve().parents[1] / "server" / "dice" / "__init__.py"
)
_dice = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_dice)


def _import_catalog_plugin(_plugin_id: str):
    return _dice




def test_dice_offers_a_tile_a_step_and_a_trigger():
    """The live run could not check P7/P8: no store plugin offered any of them."""
    from aiko.sdk import PluginConfig, PluginContext

    dice = _import_catalog_plugin("dice")
    ctx = PluginContext(plugin_id="dice", config=PluginConfig())
    dice.register(ctx)
    assert set(ctx.widgets) == {"last_roll"}
    assert set(ctx.command_steps) == {"roll"}
    assert set(ctx.triggers) == {"doubles"}
    for texts in (ctx.widgets["last_roll"].title, ctx.command_steps["roll"].label):
        assert set(texts) == {"en", "uk", "ru", "es", "ja"}


def test_the_roll_step_shows_on_the_last_roll_tile():
    dice = _import_catalog_plugin("dice")
    assert asyncio.run(dice.last_roll_tile())["value"] == "—"
    said = dice.roll_step("2d6")
    tile = asyncio.run(dice.last_roll_tile())
    assert said.startswith(f"rolled {tile['value']}")
    assert tile["caption"].endswith("(d6)")


@pytest.mark.parametrize(
    ("text", "dice"), [("2d6", (2, 6)), ("d20", (1, 20)), ("3", (3, 6)), ("", (1, 6))]
)
def test_parse_dice(text, dice):
    assert _import_catalog_plugin("dice").parse_dice(text) == dice


def test_doubles_fire_the_trigger(monkeypatch):
    from aiko.sdk import PluginConfig, PluginContext

    dice = _import_catalog_plugin("dice")
    ctx = PluginContext(plugin_id="dice", config=PluginConfig())
    fired = []

    async def fake_fire(name):
        fired.append(name)
        return []

    monkeypatch.setattr(ctx, "fire_trigger", fake_fire)

    async def roll_doubles():
        dice.register(ctx)
        monkeypatch.setattr(dice.secrets, "randbelow", lambda n: 2)
        dice._roll(2, 6)
        await asyncio.sleep(0)

    asyncio.run(roll_doubles())
    assert fired == ["doubles"]


