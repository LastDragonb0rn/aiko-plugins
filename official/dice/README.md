# Dice and coin

Chance she can be fair about: a language model is bad at being random, these tools are not.

Source: [`official/dice`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/dice). Licence: MIT.

## What it does

She rolls 1 to 20 dice with 2 to 1000 sides, flips a coin, and picks one of several options. A «Last roll» tile for the home screen, a «Roll dice» step for commands, and a «Dice come up doubles» trigger that starts commands.

## How it works

```mermaid
flowchart LR
    You -->|«roll 2d6»| Aiko
    Aiko -->|roll_dice, flip_coin, pick_one| Plugin
    Command[A command of yours] -->|step «Roll dice»| Plugin
    Plugin -->|numbers from the system's random source| Aiko
    Plugin -->|last roll| Tile[Home screen tile]
    Plugin -->|doubles| Trigger[Commands waiting for doubles]
```

One file: [`server/dice/__init__.py`](server/dice/__init__.py). The numbers come from Python's `secrets`, the operating system's source of randomness.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_tool` | `roll_dice`, `flip_coin`, `pick_one` | her calls with their arguments |
| `ctx.add_widget` | the tile `last_roll`: total and dice | a request to draw it |
| `ctx.add_command_step` | the step `roll`; answers with a line such as «rolled 7 (3, 4)» | the text typed in the step, e.g. `2d6` |
| `ctx.add_trigger` | the trigger `doubles` with its name | nothing |
| `ctx.fire_trigger` | word that doubles came up | Core runs the commands that wait for it |

## What leaves the computer

Nothing. The plugin opens no connection of its own. What a tool returns, like everything said in a talk, is read by her brain: when you chose a cloud model for it, that text goes to that provider, and to nobody else.

## Permissions

None. It can be installed with no question asked.

## Its data

Kept in memory only: nothing is written to the disk, a restart of Core forgets it, and removal leaves nothing behind.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `roll_dice` | `count`, `sides` | `rolls`, `total`, `sides` |
| `flip_coin` | none | `side`: heads or tails |
| `pick_one` | `options` | `picked`, `out_of` |

**For commands**: the step «Roll dice» (`roll`) and the trigger «Dice come up doubles» (`doubles`).

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/dice -o /tmp/dice.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/dice/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/dice/CASES.md).
