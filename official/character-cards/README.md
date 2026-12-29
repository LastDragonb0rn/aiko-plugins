# Character cards

SillyTavern character cards as new characters you can switch to.

Source: [`official/character-cards`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/character-cards). Licence: MIT.

## What it does

Reads PNG and JSON cards (V1, V2, V3) from a folder or uploaded on its page. Who the card describes becomes the character's instruction, its first message the greeting, its lorebook keyword notes. The voice and the avatar stay your choice. Cards are third-party content, often 18+: the page says so and asks for your agreement before anything is imported.

## How it works

```mermaid
flowchart LR
    Card[A card: PNG or JSON] -->|upload, or the cards folder| Page
    Page -->|import, upload, remove + 18+ agreement| Plugin
    Plugin -->|cards.py reads the card| Plugin
    Plugin -->|name, instruction, greeting, aliases, gender| Characters[Core: characters]
    Plugin -->|text + keywords| Notes[Core: keyword notes]
    Characters --> Switch[You switch to the character in the app]
```

[`cards.py`](server/character_cards/cards.py) finds the card in the picture and checks it; a file that holds no card is refused before it is saved. Importing the same card again updates the character.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_app` | the page `cards` | every request of the page |
| `ctx.characters.add` | id, name, instruction, greeting, aliases, gender, the file's name | the new character; its technical prompts stay Aiko's own |
| `ctx.characters.list` | nothing | only the characters this plugin added |
| `ctx.characters.remove` | an id | whether it was removed; only its own can be |
| `ctx.notes.add` | a lorebook entry and its keywords | the note's number |
| `ctx.notes.remove` | a note's number | whether it was removed; only its own can be |
| `ctx.config` | the shape of its settings | `folder`, when you chose one of your own |
| `ctx.data_dir` | nothing | the plugin's folder |

## What leaves the computer

Nothing. The plugin opens no connection of its own. It downloads no cards. Once you talk to the character, its instruction is part of what her brain reads.

## Permissions

| Permission | Why |
|---|---|
| `characters`: `add` | to make a character from a card; it cannot touch yours or the bundled ones |
| `memory`: `notes` | to add the lorebook as keyword notes; it cannot read or change other notes |

## Its data

In `~/.aiko/plugin-data/character-cards/`: `cards`, the card files, and `imported.json`, which card became which character. When you remove the plugin you may keep both.

## Its own API

No tools: she cannot import a card by herself.

**Requests of the page** (`aiko.call({action: ...})`); each answers with the folder, its cards and the characters

| Request | What it does |
|---|---|
| `list` | only the answer |
| `import` | `file`, `agreed`: a card from the folder |
| `upload` | `name`, `data` (base64), `agreed`: a card from this device |
| `remove` | `id`: the character and its notes |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/character-cards -o /tmp/character-cards.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/character-cards/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/character-cards/CASES.md).
