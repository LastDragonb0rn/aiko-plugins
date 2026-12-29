# Knows Apex Legends

What matters in Apex Legends, for her hints while you play. A text and no code. Not made by EA.

Source: [`official/apex-pack`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/apex-pack). Licence: MIT.

## What it does

Where things are on the screen, what to remind you of, when to keep quiet, mistakes that come back, how to play with the squad you have, and what to write down about a finished match. It works together with watching your game, by the screen or with the plugin [Watches you play](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/watch-game).

## How it works

```mermaid
flowchart LR
    Game[Apex Legends is on] --> Core
    File[game.md in this plugin] -->|read as text| Core
    Core -->|the text + the picture| Eyes[Her eyes: the model that sees]
    Eyes -->|a hint, or nothing| You
```

The whole plugin is [`game.md`](game.md) and [`plugin.toml`](plugin.toml): open them and you have read all of it. It cannot do anything on its own, because there is nothing to run. You can write the same for your game: [Teach Aiko your game](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/docs/GAME_PACKS.md).

## What it takes from Core and what it gives

It calls nothing. **Gives**: the game's name (`[game] names` in `plugin.toml`) and the text of `game.md`. **Takes**: nothing, no picture, no word you say, no setting.

## What leaves the computer

Nothing from the plugin. Core puts its text beside the pictures of the game it shows to her eyes; when you chose a cloud model for them, both go to that provider.

## Permissions

None. It can be installed with no question asked.

## Its data

None. Removing the plugin deletes the text.

## Its own API

None. Core reads seven parts of `game.md`: Screen, Remind, Quiet, Tactics, while a match begins Start, once it is over Record, and Characters, by which it tells a legend from a nickname.

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/apex-pack -o /tmp/apex-pack.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. What a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/apex-pack/CASES.md).
