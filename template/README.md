# My plugin

A plugin for [Aiko](https://github.com/LastDragonb0rn/aiko-plugins): ask her
for a fact about a number and she tells one.

Made from the starter template; the guide is
[Write a plugin](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/docs/WRITING.md).
Keep the parts below: people read them before they install.

## What it does

Ask «tell me something about 7» and she says a short fact about the number.

## How it works

```mermaid
flowchart LR
    You -->|a question| Aiko
    Aiko -->|number_fact| Plugin
    Plugin -->|the fact| Aiko
```

## What it takes from Core and what it gives

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_tool` | the function `number_fact` | her calls with the number |
| `ctx.config` | the shape of its settings | `shout`: say the fact in capitals |

## What leaves the computer

Nothing.

## Permissions

None.

## Its data

None.

## Its own API

| Tool | Arguments | Answer |
|---|---|---|
| `number_fact` | `number` | `fact`, `facts_told` |

## Build and test

```bash
uv run pytest        # or: pip install aiko-sdk pytest && pytest
```
