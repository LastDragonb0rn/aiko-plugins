# Cards: poker and durak

Texas hold'em and podkidnoy durak at one table with her, friends and their companions. Chips are play chips: nothing here is worth money.

Source: [`official/cards`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/cards). Licence: MIT.

## What it does

Two apps, «Poker» and «Durak». Sit with her or without her; a friend joins from their own Aiko app, alone or with a companion.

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

Poker is in [`holdem.py`](server/cards_game/holdem.py), durak in [`durak.py`](server/cards_game/durak.py), the deck in [`deck.py`](server/cards_game/deck.py), the stand-in bots in [`bots.py`](server/cards_game/bots.py). Cards are kept in Core: the page receives only the hands of the seats its player plays, and she sees only her own. The page is built from [`page/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/cards/page) into one HTML file.

Her move is picked by her own model from the allowed moves; a small bot in the plugin moves only when her brain is out, and the table says so. A friend's companion is played on the friend's own Core, which sends back only the move.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `TableGame` | the rules: who moves, what is allowed, who won | seats, the lobby, the page's requests and a friend's companion, the same for every table game |
| `ctx.add_app` | the page `poker` and `durak`, open to friends you let in (`guests=True`) | every request of the page, stamped by Core with who sent it |
| `ctx.choose_move` | the game as **her** seat sees it, the moves allowed, her last plan | the move her own brain picked and a one-sentence plan; nothing when her brain is out |
| `ctx.publish` | a line about what happened at the table | nothing; she may say something about it |
| `ctx.record_game` | who sat there and who won, lost or drew | nothing; Core keeps it for the players' ratings |
| `ctx.game_score` | the game's name | how many games you and she won, for the lobby |
| `ctx.data_dir` | nothing | the plugin's folder, for the game in progress |
| `ctx.add_tool` | `poker_situation`, `durak_situation` | her call when someone asks how the game goes |
| `ctx.add_sensor` | a sensor that only waits | the right to `ctx.publish` during a conversation |

## What leaves the computer

The plugin opens no connection of its own. When a friend plays, Core sends their app what their seats may see: their own cards, how many the others hold, and the table. Her brain is given what her seat sees; when you chose a cloud model for it, that goes to that provider.

## Permissions

| Permission | Why |
|---|---|
| `memory`: `games` | to keep who won, for the ratings; it cannot read her memory |
| `brain`: `play` | to ask her model for her move; it cannot hold a conversation of its own |

## Its data

The game in progress, `table-poker.pickle` and `table-durak.pickle` in `~/.aiko/plugin-data/cards/`, so that it goes on after a restart; a table nobody touched for a day starts anew. Removing the plugin deletes it. Finished games' results are in Core's memory and stay.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `poker_situation` | none | chips, the pot, the board, whose move; never anyone's cards |
| `durak_situation` | none | cards left in each hand, trumps, the bout, whose move; never which cards |

**Requests of the page** (`aiko.call({op: ...})`)

| Request | What it does |
|---|---|
| `state` | what this player may see; asked about once a second |
| `sit`, `leave` | take a seat, alone or with a companion; get up |
| `start`, `end` | start a game; the host ends one nobody will finish |
| `act` | a move: `seat` and `action`: in poker `fold`, `check`, `call`, `raise`, `allin`; in durak `attack`, `defend`, `take`, `pass` |
| `hello`, `decide`, `news` | asked by a friend's page of the friend's **own** Core (`aiko.home`): who the companion is, what move it makes, how the game ended |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
(cd official/cards/page && npm ci && npm run build && npm test)   # builds the page into server/
uv run aiko-registry pack official/cards -o /tmp/cards.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/cards/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/cards/CASES.md).
