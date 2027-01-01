# Tic-tac-toe

A plugin for [Aiko](https://github.com/LastDragonb0rn/aiko-plugins): play
tic-tac-toe with her on a page in the app. She chooses her own moves and talks
about the game. Licence: MIT.

An example to copy from, not a plugin of the store: a whole `TableGame` with a
page in one HTML file and no build step. A coding agent made it with the skills
of [`agent-skills/`](../../agent-skills) alone.

## What it does

Open **Apps → Tic-tac-toe**, press **Sit down**, then **Start**, and tap a cell.
X begins, and the two of you take turns to play X. She says what she did and the
idea behind it while a conversation with her is on, and can answer «how is our
game going?». A friend who opens the page from their own Aiko app can take the
second seat instead of her (sit down with «Play with my companion» off).

## How it works

```mermaid
flowchart LR
    You -->|taps on the page| Core
    Core -->|request + who sent it| Plugin[Plugin: seats and rules]
    Plugin -->|the board + free cells| Brain[Her brain]
    Brain -->|her move and her plan| Plugin
    Plugin -->|what happened| Aiko[She says something]
    Plugin -->|who won| Memory[(Core's memory)]
```

The rules are in `server/tic_tac_toe/board.py`. Her own model picks each of her
moves from the free cells; the small bot in `bot.py` moves only when her brain
is out, and the page says so. The page is `page.html`, with no build step.

## What it takes from Core and what it gives

| Call | Gives | Takes |
|---|---|---|
| `TableGame` | the rules: who moves, what is allowed, who won | seats and the page's requests |
| `ctx.add_app` | the page `tic_tac_toe`, open to friends you let in (`guests=True`) | every request of the page, with who sent it |
| `ctx.choose_move` | the board, the free cells, her last plan | the move her brain picked and a short plan; nothing when her brain is out |
| `ctx.publish` | a line about what happened in the game | nothing; she may say something about it |
| `ctx.record_game` | who played and who won, lost or drew | nothing; Core keeps it for the ratings |
| `ctx.game_score` | the game's name | how many games you and she won |
| `ctx.data_dir` | nothing | the plugin's folder, for the game in progress |
| `ctx.add_tool` | `tic_tac_toe_situation` | her call when someone asks how the game goes |
| `ctx.add_sensor` | a sensor that only waits | the right to `ctx.publish` during a conversation |

## What leaves the computer

The plugin opens no connection of its own. When a friend plays, Core sends their
app the board and the names at the table. Her brain is given the board; if you
chose a cloud model for it, that goes to that provider.

## Permissions

| Permission | Why |
|---|---|
| `brain`: `play` | to ask her model for her move; it cannot hold a conversation of its own |
| `memory`: `games` | to keep who won, for the score and the ratings; it cannot read her memory |

## Its data

The game in progress, `table-tic-tac-toe.pickle` in
`~/.aiko/plugin-data/tic-tac-toe/`, so that it goes on after a restart. The
results of finished games are in Core's memory.

## Its own API

| Tool | Arguments | Answer |
|---|---|---|
| `tic_tac_toe_situation` | none | `situation`: the game in words: the marks, whose move, who won |

Requests of the page (`aiko.call({op: ...})`): `state`, `sit`, `leave`, `start`,
`end`, and `act` with `seat` and `cell` (`[row, column]` from 0).

## Build and test

```bash
uv run pytest        # or: pip install aiko-sdk pytest && pytest
```
