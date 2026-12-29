# Dominoes

Dominoes for two to four: you, her, a friend and the friend's companion, each for themself.

Source: [`official/dominoes`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/dominoes). Licence: MIT.

## What it does

Everyone has a hidden hand. Points are kept from round to round until people get up. The table is flat or 3D.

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

The rules are in [`rules.py`](server/dominoes_game/rules.py), the stand-in bot in [`bot.py`](server/dominoes_game/bot.py). Hands are kept in Core: the page receives only the tiles of the seats its player plays. The page is built from [`page/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/dominoes/page) into one HTML file.

Her move is picked by her own model from the allowed moves; a small bot in the plugin moves only when her brain is out, and the table says so. A friend's companion is played on the friend's own Core, which sends back only the move.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `TableGame` | the rules: who moves, what is allowed, who won | seats, the lobby, the page's requests and a friend's companion, the same for every table game |
| `ctx.add_app` | the page `dominoes`, open to friends you let in (`guests=True`) | every request of the page, stamped by Core with who sent it |
| `ctx.choose_move` | the game as **her** seat sees it, the moves allowed, her last plan | the move her own brain picked and a one-sentence plan; nothing when her brain is out |
| `ctx.publish` | a line about what happened at the table | nothing; she may say something about it |
| `ctx.record_game` | who sat there and who won, lost or drew | nothing; Core keeps it for the players' ratings |
| `ctx.game_score` | the game's name | how many games you and she won, for the lobby |
| `ctx.data_dir` | nothing | the plugin's folder, for the game in progress |
| `ctx.add_tool` | `dominoes_situation` | her call when someone asks how the game goes |
| `ctx.add_sensor` | a sensor that only waits | the right to `ctx.publish` during a conversation |

## What leaves the computer

The plugin opens no connection of its own. When a friend plays, Core sends their app what their seats may see: their own tiles, how many the others hold, and the table. Her brain is given what her seat sees; when you chose a cloud model for it, that goes to that provider.

## Permissions

| Permission | Why |
|---|---|
| `memory`: `games` | to keep who won, for the ratings; it cannot read her memory |
| `brain`: `play` | to ask her model for her move; it cannot hold a conversation of its own |

## Its data

The game in progress, `table-dominoes.pickle` in `~/.aiko/plugin-data/dominoes/`, so that it goes on after a restart; a table nobody touched for a day starts anew. Removing the plugin deletes it. Finished games' results are in Core's memory and stay.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `dominoes_situation` | none | the round in words: tiles in each hand, points, whose move; never which tiles |

**Requests of the page** (`aiko.call({op: ...})`)

| Request | What it does |
|---|---|
| `state` | what this player may see; asked about once a second |
| `sit`, `leave` | take a seat, alone or with a companion; get up |
| `start`, `end` | start a game; the host ends one nobody will finish |
| `act` | a move: `seat` and `action`: `place` with `tile` and `end`, `draw` or `pass` |
| `hello`, `decide`, `news` | asked by a friend's page of the friend's **own** Core (`aiko.home`): who the companion is, what move it makes, how the game ended |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
(cd official/dominoes/page && npm ci && npm run build && npm test)   # builds the page into server/
uv run aiko-registry pack official/dominoes -o /tmp/dominoes.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/dominoes/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/dominoes/CASES.md).
