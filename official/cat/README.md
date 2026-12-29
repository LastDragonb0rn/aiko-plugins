# Cat

A little cat that lives with her.

Source: [`official/cat`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/cat). Licence: MIT.

## What it does

It gets hungry in about eight hours and bored in about four, also while nobody talks to her. Ask her to feed, pet or play with it, give it a name, or ask how it is. A «Cat» tile shows its mood, and a command can feed it every morning.

## How it works

```mermaid
flowchart LR
    You -->|«feed the cat»| Aiko
    Aiko -->|feed_cat| Plugin
    Command[A command on a clock] -->|step «Feed the cat»| Plugin
    Plugin <-->|name, hunger, boredom, affection, time| File[(cat.json)]
    Plugin -->|how the cat is| Aiko
    Plugin -->|mood| Tile[Home screen tile]
```

One file: [`server/cat/__init__.py`](server/cat/__init__.py). Nothing runs in the background: the hours since it was last seen are counted in when somebody looks.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_tool` | the five functions below | her calls with their arguments |
| `ctx.add_widget` | the tile `mood` in five languages | a request to draw it |
| `ctx.add_command_step` | the step `feed`; answers with a line on how hungry it is now | the food typed in the step |

## What leaves the computer

Nothing. The plugin opens no connection of its own. What a tool returns, like everything said in a talk, is read by her brain: when you chose a cloud model for it, that text goes to that provider, and to nobody else.

## Permissions

None. It can be installed with no question asked.

## Its data

One small file, `~/.aiko/plugin-data/cat/cat.json`: the cat's name, three numbers and two times. Removing the plugin deletes it.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `cat_status` | none | `name`, `mood`, `hunger`, `boredom`, `affection` |
| `feed_cat` | `food`: food, fish, treat or milk | the same, and `fed`, `was_full` |
| `pet_cat` | none | the same, and `petted` |
| `play_with_cat` | none | the same, and `played` |
| `name_cat` | `name` | the same with the new name |

**For commands**: the step «Feed the cat» (`feed`).

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/cat -o /tmp/cat.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/cat/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/cat/CASES.md).
