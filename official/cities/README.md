# Cities

The word game by voice: each city starts with the last letter of the one before.

Source: [`official/cities`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/cities). Licence: MIT.

## What it does

She hosts and plays along, alone with you or with friends in Discord, up to eight players. The plugin keeps the cities already named, the letter that comes next, whose turn it is and the score; three misses and a player is out.

## How it works

```mermaid
sequenceDiagram
    participant P as Players
    participant A as Aiko
    participant C as Plugin
    P->>A: «Let's play Cities»
    A->>C: cities_start(first_city)
    P->>A: a city
    A->>C: cities_move(city)
    C-->>A: accepted or why not, next letter
    A->>C: cities_my_move(city)
    C-->>A: accepted, wait for the next one
    A->>P: says her city
```

The plugin checks the letter and the repeats. When one side names two cities in a row, the one between was said and not recorded: the plugin asks her for it, and nobody loses a try. Whether a city exists is judged by her own model: the plugin has no list of cities. One file: [`server/cities/__init__.py`](server/cities/__init__.py).

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_tool` | the functions below | her calls with their arguments |
| `ctx.add_game` | the game's name, one line about it, how many can play | nothing; she offers it when someone says «let's play» |
| `speaker` | the tool call she made | who said it: a key, a name and whether it is sure (`Speaker`) |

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
| `cities_start` | `first_city` (optional) | the rules, and her first city when given |
| `cities_move` | `city` | `accepted`, `next_letter`, or `reason` and `misses` |
| `cities_my_move` | `city` | the same for her own turn |
| `cities_give_up` | none | `out`, and `winner` when one is left |
| `cities_score` | none | the table |
| `cities_end` | none | the final table |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/cities -o /tmp/cities.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/cities/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/cities/CASES.md).
