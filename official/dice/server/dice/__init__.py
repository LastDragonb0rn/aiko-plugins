"""Dice, a coin, and a pick among options: chance she can be fair about.

The model is bad at being random; these tools are not. The plugin also shows
what SDK 1.5 offers: a "Last roll" tile for the Today board, a "Roll dice"
step for commands, and a "Doubles" trigger that starts commands when two or
more dice come up the same.
"""

import asyncio
import re
import secrets

from aiko.sdk import PluginContext
from pipecat.services.llm_service import FunctionCallParams

MAX_DICE = 20
MAX_SIDES = 1000

# The last roll, for the tile: {"rolls": [...], "total": n, "sides": n}.
_last: dict = {}
# The plugin's context, set by register(), for firing the trigger.
_ctx: "PluginContext | None" = None
# The loop register() ran on, for firing the trigger from the step's thread.
_loop: "asyncio.AbstractEventLoop | None" = None


def _roll(count: int, sides: int) -> dict:
    count = max(1, min(MAX_DICE, int(count)))
    sides = max(2, min(MAX_SIDES, int(sides)))
    rolls = [secrets.randbelow(sides) + 1 for _ in range(count)]
    result = {"rolls": rolls, "total": sum(rolls), "sides": sides}
    _last.clear()
    _last.update(result)
    if len(rolls) > 1 and len(set(rolls)) == 1 and _ctx is not None:
        _fire_doubles()
    return result


def _fire_doubles() -> None:
    """Start the commands on the Doubles trigger, from a thread or the loop."""
    ctx = _ctx
    if ctx is None:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None:
        loop.create_task(ctx.fire_trigger("doubles"))
    elif _loop is not None:
        asyncio.run_coroutine_threadsafe(ctx.fire_trigger("doubles"), _loop)


def parse_dice(text: str) -> tuple[int, int]:
    """Read "2d6", "d20" or "3" (three ordinary dice) into (count, sides)."""
    match = re.fullmatch(r"\s*(\d*)\s*d\s*(\d+)\s*", text.lower())
    if match:
        return int(match.group(1) or 1), int(match.group(2))
    if text.strip().isdigit():
        return int(text.strip()), 6
    return 1, 6


async def last_roll_tile() -> dict:
    """The "Last roll" tile: the total big, the dice under it."""
    if not _last:
        return {"value": "—", "caption": ""}
    rolls = " + ".join(str(r) for r in _last["rolls"])
    return {"value": str(_last["total"]), "caption": f"{rolls} (d{_last['sides']})"}


def roll_step(value: str) -> str:
    """The "Roll dice" command step: rolls what the value says, e.g. "2d6"."""
    result = _roll(*parse_dice(value or "1d6"))
    return f"rolled {result['total']} ({', '.join(map(str, result['rolls']))})"


async def roll_dice(params: FunctionCallParams, count: int = 1, sides: int = 6):
    """Roll dice for the person and say what came up.

    Args:
        count: How many dice, 1 to 20.
        sides: Sides on each die, 2 to 1000 (6 for an ordinary die, 20 for a d20).
    """
    await params.result_callback(_roll(count, sides))


async def flip_coin(params: FunctionCallParams):
    """Flip a coin: heads or tails."""
    await params.result_callback({"side": secrets.choice(["heads", "tails"])})


async def pick_one(params: FunctionCallParams, options: list[str]):
    """Pick one of several options fairly, when the person cannot decide.

    Args:
        options: The options to choose from, as the person said them.
    """
    choices = [o for o in (str(x).strip() for x in options) if o]
    if not choices:
        await params.result_callback({"error": "no options given"})
        return
    await params.result_callback({"picked": secrets.choice(choices), "out_of": len(choices)})


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx, _loop
    _ctx = ctx
    try:
        _loop = asyncio.get_running_loop()
    except RuntimeError:
        _loop = None
    ctx.add_tool(roll_dice)
    ctx.add_tool(flip_coin)
    ctx.add_tool(pick_one)
    ctx.add_widget(
        "last_roll",
        {"en": "Last roll", "uk": "Останній кидок", "ru": "Последний бросок", "es": "Última tirada", "ja": "前回の出目"},
        last_roll_tile,
    )
    ctx.add_command_step(
        "roll",
        {"en": "Roll dice", "uk": "Кинути кубики", "ru": "Бросить кубики", "es": "Tirar los dados", "ja": "サイコロを振る"},
        roll_step,
        hint="2d6",
    )
    ctx.add_trigger(
        "doubles",
        {"en": "Dice come up doubles", "uk": "На кубиках дубль", "ru": "На кубиках дубль", "es": "Salen dobles", "ja": "ゾロ目が出る"},
    )
