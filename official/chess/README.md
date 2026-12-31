# Chess

Chess with her, by voice or on a 3D board where two little players move the pieces.

Source: [`official/chess`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/chess). Licence: MIT.

## What it does

Say your move or tap it. She thinks each of her moves over herself, talks about the game, and a bar shows who is winning. Levels easy, normal and hard; flat or 3D; a «Chess» tile on the home screen.

## How it works

```mermaid
flowchart LR
    You -->|say a move| Aiko
    Aiko -->|chess_move| Plugin
    Board[The board in the app] -->|move, new, resign, settings| Plugin
    Plugin -->|engine.py checks the move and drops losing answers| Plugin
    Plugin -->|position + sound moves + her plan| Brain[Her brain]
    Brain -->|her move and plan| Plugin
    Plugin -->|the position| Board
    Plugin -->|what happened| Aiko
    Plugin -->|who won| Memory[(Core's memory)]
```

The rules and a small search are in [`engine.py`](server/chess_game/engine.py). A language model cannot count exchanges, so the engine first leaves out the moves that give a piece away. Her own model then chooses among the rest and keeps a short plan. The engine moves for her only when her brain is out, and the board says so. The page is built from [`page/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/chess/page) into one HTML file. The flat board's pieces are by Colin M.L. Burnett, BSD licence, see [`PIECES-LICENSE.txt`](server/chess_game/PIECES-LICENSE.txt).

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_tool` | the five functions below | her calls with their arguments |
| `ctx.add_app` | the page `board` | every request of the page |
| `ctx.choose_move` | the position in words, the moves to choose from, her plan, the difficulty | the move her brain picked and her new plan; nothing when her brain is out |
| `ctx.publish` | what happened on the board, and whether a word from her is asked for | nothing; she may comment |
| `ctx.record_game` | who won, lost or drew | nothing; Core keeps it for the players' ratings |
| `ctx.game_score` | the game's name | how many games you and she won, told to her at the start |
| `ctx.add_widget` | the tile `game`: whose move, the last moves | a request to draw it |
| `ctx.data_dir` | nothing | the plugin's folder |
| `ctx.add_sensor` | a sensor that only waits | the right to `ctx.publish` during a conversation |
| `ctx.on_unload` | what to do when it is turned off or updated: drop the move she is thinking about | a call at that moment |

## What leaves the computer

The plugin opens no connection of its own: the engine is its own Python code. The position and her moves go to her brain; when you chose a cloud model for it, that goes to that provider.

## Permissions

| Permission | Why |
|---|---|
| `brain`: `play` | to ask her model for her move; it cannot hold a conversation of its own |
| `memory`: `games` | to keep who won, for the ratings; it cannot read her memory |

## Its data

Two files in `~/.aiko/plugin-data/chess/`: `game.json`, the game in progress (it goes on after a restart or an update), and `settings.json`, the board's three switches. Removing the plugin deletes both. Finished games' results are in Core's memory and stay.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `chess_new_game` | `person_plays`, `level`, `first_move` | the board, and her first move when she has white |
| `chess_move` | `move_text`: `e4`, `Nf3`, `O-O`, `e7e8q` | your move, hers, her plan, the board, or `error` |
| `chess_board` | none | the board, the last moves, the result |
| `chess_situation` | none | the game in words: who is ahead, whose move |
| `chess_resign` | none | the result |

**Requests of the page** (`aiko.call({op: ...})`); each answers with the whole state of the board

| Request | What it does |
|---|---|
| `state` | the position, whose move, the moves so far; asked about once a second |
| `move` | `uci`: your move |
| `new` | `person_plays`: a new game |
| `resign` | you give up |
| `settings` | `walk`, `sound`, `bar`: the board's switches |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
(cd official/chess/page && npm ci && npm run build && npm test)   # builds the page into server/
uv run aiko-registry pack official/chess -o /tmp/chess.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/chess/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/chess/CASES.md).
