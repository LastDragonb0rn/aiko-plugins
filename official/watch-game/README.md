# Watches you play

She sees your game through a copy of OBS of her own and speaks up when it helps. She presses nothing in the game. Experimental, Windows only.

Source: [`official/watch-game`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/watch-game). Licence: MIT.

## What it does

Say «let's play»: OBS starts by itself, for any game, about a minute and a half after the game has (`UNDER_WAY_S`): begun beside it, a game stayed at 30 frames a second. It closes with the game, and does not come back by itself within eight minutes of being closed (`REST_S`); asked for, it does. When something has happened (a fight just ended, another screen came) she looks at it, and Core decides whether it is worth a word. «Stop watching» closes OBS. On the page: set up, what she sees now, how often she speaks, start by itself with a game.

Every match she sees to its results goes into a journal by itself: when, how long, how it ended, and what the game's own pack names (for Apex Legends the map, the squad, the place, kills, damage). Ask «how did I play today?», put a match right or delete it, by voice or on the page. What she could not read stays empty. A switch on the page turns the journal off. In a wide window the settings stand on the left and the matches are a table with pages; on a phone they are a list.

From ten matches with a known place on, her plan at the start of a match may name what the journal shows: the landing on this map that goes better or worse than the others, or a character of the squad your better matches were played with. When you close the game after two matches or more, she says one or two sentences about the evening, aloud in a conversation, else as a private message; not in quiet hours. All of it is counted by code ([`past.py`](server/watch_game/past.py)), and the switch of the journal turns it off too.

## How it works

```mermaid
flowchart LR
    subgraph PC[The PC with the game: device/]
        Game -->|Windows Graphics Capture| OBS[Our own copy of OBS]
        OBS -->|small JPEG, three a second| Moments[moments.py: did something happen?]
    end
    subgraph CorePC[Core: server/]
        Plugin -->|ctx.watch.moment| Watch[Core: is it worth a word?]
        Watch --> Eyes[Her eyes: the model that sees]
        Eyes --> Aiko
    end
    Moments -->|one to four pictures of a moment| Plugin
    Plugin -->|state, install, watch, stop, peek| PC
    You -->|«let's play»| Aiko
    Aiko -->|get_ready_to_play| Plugin
```

- [`server/watch_game/__init__.py`](server/watch_game/__init__.py): Core's part: the tools, the page, start and stop.
- [`device/watch_game_device/obs.py`](device/watch_game_device/obs.py): OBS. The official zip, one version pinned by its SHA-256, kept in the plugin's folder. **Your own OBS, its scenes and its stream key are never touched**, and nothing is streamed or recorded. OBS opens no port: [`door.lua`](device/watch_game_device/door.lua) inside it calls the app on this computer only, with a new token at every start.
- [`journal.py`](server/watch_game/journal.py): the journal of matches, a text file.
- [`windows.py`](device/watch_game_device/windows.py): which window is a game.
- [`moments.py`](device/watch_game_device/moments.py): compares tiny grey pictures; no model and no knowledge of any game.

The game is captured from the outside, the way a screenshot is. OBS's «Game Capture», which puts a library into the game, is deleted from the copy, because of anti-cheat programs.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.on_match` | what to do with a finished match | the game, the result, the minutes and what the game's pack names |
| `ctx.add_match_past` | what earlier matches show, a few lines | the game and what is known of the match that begins |
| `ctx.on_watch_request` | OBS on, and the answer for her, or nothing when OBS is not there | her own `watch_game` call: the game's name |
| `ctx.think` | the counted facts of an evening | one or two sentences in her manner |
| `ctx.tell_owner` | those sentences | whether they reached you |
| `ctx.add_tool` | the five functions below | her calls with their arguments |
| `is_owner` | the tool call | whether you asked, and not a guest |
| `ctx.watch.start` | the game's name | nothing, or why her eyes are off |
| `ctx.watch.moment` | one to four pictures and how old each is | whether she said something |
| `ctx.watch.stop` | nothing | she stops looking |
| `ctx.watch.ready` | nothing | whether her eyes are on at all |
| `ctx.watch.game` | nothing | the game she watches now, or empty |
| `ctx.watch.talk` | nothing | how often she speaks in games |
| `ctx.watch.set_talk` | `rare`, `normal` or `often` | the setting is changed |
| `ctx.screen.games` | nothing | the installed games: names and folders |
| `ctx.screen.playing` | nothing | the game in front now, by its window |
| `ctx.device.send` | `{do: state | install | watch | stop | peek}` to the PC part | nothing; the answer comes as a message |
| `ctx.device.on_message` | what to do with the PC part's messages | `{event: state | moment | peek}` |
| `ctx.device.on_connection` | what to do when the PC comes or goes | whether it is connected |
| `ctx.device.connected` | nothing | whether the PC is there |
| `ctx.device.pc_name` | nothing | its name, for the page |
| `ctx.add_app` | the page `game` | every request of the page |
| `ctx.open_app` | which setting to light up | whether it opened |
| `ctx.add_sensor` | a look every few seconds, also with no conversation | the time to run |
| `ctx.set_status` | one line: waiting, watching, what is wrong | nothing; the plugin's card shows it |
| `ctx.set_next_step` | the page while OBS is missing | nothing; the card shows the button |
| `ctx.data_dir` | nothing | the plugin's folder, on Core's computer and on the PC |
| `ctx.on_unload` | what to do when it is turned off: close OBS | a call at that moment |
| `ctx.send` | PC part: `{event: ...}` to Core's part | nothing |
| `ctx.on_message` | PC part: what to do with `{do: ...}` | the messages of Core's part |
| `ctx.on_disconnect` | PC part: close OBS after a minute | a call when Core is gone |
| `ctx.add_picture_source` | PC part: the source `obs` and how to read it | a request for a picture at every look of hers |

## What leaves the computer

What the journal shows, as text, goes to her model for a plan or a word about the evening. The pictures of a moment go from the PC to your Core, and from there to the model that is her eyes: when you chose a cloud model for it, they go to that provider. Between moments the last eight seconds stay in the PC's memory and are never written to the disk. OBS is downloaded once, after your own press, from its GitHub releases; OBS itself asks obsproject.com for its list of services when it starts.

## Permissions

| Permission | Why |
|---|---|
| `screen`: `look` | which games are installed and which one is in front |
| `screen`: `source` | to give her OBS's picture instead of the screen's |
| `screen`: `watch` | to have her watch a game, show her a moment, and be told of a finished match |
| `brain`: `think` | one or two sentences about the evening, from the counted facts |
| `device`: `programs` | to start and close its copy of OBS |
| `device`: `downloads` | to fetch it |
| `network`: `github.com`, `release-assets.githubusercontent.com` | where OBS's releases are |
| `network`: `obsproject.com` | what OBS itself asks at its start |

## Its data

On Core's computer `settings.json` in `~/.aiko/plugin-data/watch-game/`: whether to start by itself and whether to keep the journal; `matches/journal.json`: the matches, only text, no other players' names. On the PC the copy of OBS, in the plugin's folder there. No pictures are kept. Removing the plugin deletes both; the journal only if you say so when asked.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `get_ready_to_play` | `game` (optional) | `ready`, `watching`, or `why` not |
| `stop_watching_play` | none | `watching`: false |
| `change_game_watching` | `setting` (`talk`, `auto`, `journal`), `value` | `changed`, and the page opens there |
| `look_in_match_journal` | `game`, `count` (both optional) | the matches it found, and what code counted in them |
| `correct_match_journal` | `field`, `value`, `match_id`, `forget` | `now`: the match, or `deleted` |

Only the owner may use them.

**Requests of the page** (`aiko.call({op: ...})`)

| Request | What it does |
|---|---|
| `state` | the step, the game, the settings |
| `install` | fetch OBS, then start |
| `start`, `stop` | watch, or stop and close OBS |
| `peek` | one small picture of what she sees |
| `set` | `setting`, `value` |
| `matches` | the journal, by game; `most` and `skip` for a page of it |
| `forget_match`, `forget_game` | delete one match, or all of a game |
| `undo` | take back what she changed by voice |

**Between its two parts**: `{do: ...}` from Core and `{event: ...}` from the PC, listed at the top of [`device/watch_game_device/__init__.py`](device/watch_game_device/__init__.py).

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/watch-game -o /tmp/watch-game.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/watch-game/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/watch-game/CASES.md).
