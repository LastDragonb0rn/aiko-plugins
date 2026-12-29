# Quiz

A quiz by voice on any topic: she asks, the players answer, the plugin keeps score.

Source: [`official/quiz`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/quiz). Licence: MIT.

## What it does

Pick a topic and up to 30 questions. She makes the questions up and judges the answers; the plugin remembers the round, the right answer to the open question and everybody's points. Alone or with friends in a Discord voice channel, up to ten players.

## How it works

```mermaid
sequenceDiagram
    participant P as Players
    participant A as Aiko
    participant Q as Plugin
    P->>A: «A quiz about space»
    A->>Q: quiz_start(topic, rounds)
    loop each round
        A->>Q: quiz_ask(question, answer)
        A->>P: asks the question
        P->>A: an answer
        A->>Q: quiz_answer(correct)
        Q-->>A: right answer, points, rounds left
    end
    A->>Q: quiz_end()
    Q-->>A: the table and the winners
```

The questions and the judging are hers, so they are as good as the model you chose for her. She writes the right answer down before she asks, so she cannot change it later. One file: [`server/quiz/__init__.py`](server/quiz/__init__.py).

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
| `quiz_start` | `topic`, `rounds` | `started`, `topic`, `rounds` |
| `quiz_ask` | `question`, `answer` | `round`, `of` |
| `quiz_answer` | `correct` | `right_answer`, `points`, `rounds_left` |
| `quiz_skip` | none | `right_answer`, `rounds_left` |
| `quiz_score` | none | the table |
| `quiz_end` | none | the table and `winners` |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/quiz -o /tmp/quiz.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/quiz/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/quiz/CASES.md).
