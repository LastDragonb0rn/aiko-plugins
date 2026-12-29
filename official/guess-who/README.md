# Guess who I am

Yes-or-no questions by voice until someone names the character.

Source: [`official/guess-who`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/guess-who). Licence: MIT.

## What it does

Either she thinks of a famous person or character and you ask, or you think and she asks. Twenty questions to a round, up to eight players, alone or with friends in Discord. A point for every right guess.

## How it works

```mermaid
sequenceDiagram
    participant P as Players
    participant A as Aiko
    participant G as Plugin
    P->>A: «Guess who I am!»
    A->>G: guess_start(mode, secret)
    loop up to 20 questions
        P->>A: a yes-or-no question
        A->>G: guess_question()
        G-->>A: her secret again, questions left
        A->>P: yes or no
    end
    P->>A: a name
    A->>G: guess_try(name)
    G-->>A: right or not, points
```

The plugin keeps her secret, so her answers stay about the same character from the first question to the last. One file: [`server/guess_who/__init__.py`](server/guess_who/__init__.py).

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
| `guess_start` | `mode` (`she_thinks` or `they_think`), `secret` | `started`, `questions_allowed` |
| `guess_question` | none | `questions`, `left`, and her `secret` |
| `guess_try` | `name` | `right`, `points`, or `left` |
| `guess_was_right` | `right` | `you_won` |
| `guess_reveal` | none | `secret` |
| `guess_score` | none | the table |
| `guess_end` | none | the final table |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/guess-who -o /tmp/guess-who.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/guess-who/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/guess-who/CASES.md).
