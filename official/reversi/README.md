# Reversi

Reversi with her, friends and their companions.

Source: [`official/reversi`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/reversi). Licence: MIT.

## What it does

You against her, or your side against a friend's; teammates move in turn. The board is flat or 3D, a bar shows who is ahead.

## How it works

```mermaid
flowchart LR
    You -->|taps on the page| Core
    Friend[A friend's Aiko app] -->|home network or Hamachi, after your «Allow»| Core
    Core -->|request + who sent it| Plugin[Plugin: seats and rules]
    Plugin -->|what only that player may see| Core
    Plugin -->|her view + allowed moves| Brain[Her brain]
    Brain -->|her move| Plugin
    Friend -.->|decide: asks for the companion's move| FriendCore[The friend's own Core]
    Plugin -->|who won| Memory[(Core's memory)]
```

The rules are in [`board.py`](server/reversi_game/board.py), the stand-in bot in [`bot.py`](server/reversi_game/bot.py). The page is built from [`page/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/reversi/page) into one HTML file.

Her move is picked by her own model from the allowed moves; a small bot in the plugin moves only when her brain is out, and the table says so. A friend's companion is played on the friend's own Core, which sends back only the move.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `TableGame` | the rules: who moves, what is allowed, who won | seats, the lobby, the page's requests and a friend's companion, the same for every table game |
| `two_sides` | who sits at the table | which two sides they make |
| `ctx.add_app` | the page `reversi`, open to friends you let in (`guests=True`) | every request of the page, stamped by Core with who sent it |
| `ctx.choose_move` | the game as **her** seat sees it, the moves allowed, her last plan | the move her own brain picked and a one-sentence plan; nothing when her brain is out |
| `ctx.publish` | a line about what happened at the table | nothing; she may say something about it |
| `ctx.record_game` | who sat there and who won, lost or drew | nothing; Core keeps it for the players' ratings |
| `ctx.game_score` | the game's name | how many games you and she won, for the lobby |
| `ctx.data_dir` | nothing | the plugin's folder, for the game in progress |
| `ctx.add_tool` | `reversi_situation` | her call when someone asks how the game goes |
| `ctx.add_sensor` | a sensor that only waits | the right to `ctx.publish` during a conversation |

## What leaves the computer

The plugin opens no connection of its own. When a friend plays, Core sends their app what their seats may see: the whole board, as in reversi nothing is hidden. Her brain is given what her seat sees; when you chose a cloud model for it, that goes to that provider.

## Permissions

| Permission | Why |
|---|---|
| `memory`: `games` | to keep who won, for the ratings; it cannot read her memory |
| `brain`: `play` | to ask her model for her move; it cannot hold a conversation of its own |

## Its data

The game in progress, `table-reversi.pickle` in `~/.aiko/plugin-data/reversi/`, so that it goes on after a restart; a table nobody touched for a day starts anew. Removing the plugin deletes it. Finished games' results are in Core's memory and stay.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `reversi_situation` | none | the game in words: discs on each side, who leads, whose move |

**Requests of the page** (`aiko.call({op: ...})`)

| Request | What it does |
|---|---|
| `state` | what this player may see; asked about once a second |
| `sit`, `leave` | take a seat, alone or with a companion; get up |
| `start`, `end` | start a game; the host ends one nobody will finish |
| `act` | a move: `seat` and `cell`, the row and the column |
| `hello`, `decide`, `news` | asked by a friend's page of the friend's **own** Core (`aiko.home`): who the companion is, what move it makes, how the game ended |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
(cd official/reversi/page && npm ci && npm run build && npm test)   # builds the page into server/
uv run aiko-registry pack official/reversi -o /tmp/reversi.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/reversi/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/reversi/CASES.md).
