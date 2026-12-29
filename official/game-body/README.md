# Game body

She plays a game herself on the gaming PC, with keyboard and mouse, and talks about what she does. Experimental.

Source: [`official/game-body`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/game-body). Licence: MIT.

## What it does

Ask her to play a game that is open on that PC. Her own model decides what to do and what to say; the hands are [Lumine 2](https://github.com/LumineResearch/Lumine2) (Apache-2.0), a model that looks at the screen five times a second and presses keys. It needs a strong graphics card: a server of your own, or a card rented on RunPod **for money, on your account**, only while she plays. Only the owner can start it.

It has not been run against a rented card yet.

## How it works

```mermaid
flowchart LR
    You -->|«play Cyberpunk yourself»| Aiko
    Aiko -->|play_game| Body[controller.py]
    subgraph Core[Core: server/]
        Body -->|no server of your own| Pod[pod.py]
    end
    Pod -->|rent, watch, end| RunPod[Graphics card on RunPod: Lumine 2 server]
    Body -->|do: play| Client
    subgraph PC[The gaming PC: device/]
        Client[Lumine 2 client] -->|keys, mouse| Game
        Game -->|screen| Client
    end
    Client <-->|pictures, actions| RunPod
    Client -->|its thoughts| Body
    Body -->|notes about what she does| Aiko
```

- [`server/game_body/controller.py`](server/game_body/controller.py): start, follow, stop.
- [`server/game_body/pod.py`](server/game_body/pod.py): the rented card. It is ended 15 minutes after she stops (a setting), and a watchdog inside it ends it when Core is gone.
- [`device/game_body_device/install.py`](device/game_body_device/install.py): fetches the client, at one pinned commit.
- [`device/game_body_device/runner.py`](device/game_body_device/runner.py): starts it, reads its log, stops it with Ctrl+F12, the client's own stop key, and lets go of every key.

When the PC loses Core, the game body stops at once.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_tool` | `play_game`, `stop_playing` | her calls with their arguments |
| `is_owner` | the tool call | whether you asked, and not a guest |
| `ctx.publish` | what the body does and thinks | nothing; she may talk about it |
| `ctx.add_sensor` | the sensor that sends those notes | the time to run during a conversation |
| `ctx.add_button` | «Install the game client», «Stop playing», «End the game server» | your press |
| `ctx.set_status` | one line: starting, playing, what is wrong | nothing; the plugin's card shows it |
| `ctx.config` | the shape of its settings | your server's address, the model, the cards to rent, the minutes until the end, how often she comments, the monitor |
| `ctx.gpu.available` | nothing | whether a RunPod key is set in Core; the plugin never sees the key |
| `ctx.gpu.create` | which card and what to run on it | the rented pod |
| `ctx.gpu.get` | the pod's number | its state |
| `ctx.gpu.exec` | a command for the pod: read its log, renew its heartbeat | the output |
| `ctx.gpu.terminate` | the pod's number | it is ended |
| `ctx.gpu.proxy_url` | the pod's number and port | its address |
| `ctx.gpu.defaults` | nothing | Core's own rules for pods: volume, time limit, watchdog |
| `ctx.device.send` | `{do: state | install | play | stop}` to the PC part | nothing; the answer comes as a message |
| `ctx.device.on_message` | what to do with the PC part's messages | `{event: state | started | thought | stopped | error}` |
| `ctx.device.on_connection` | what to do when the PC comes or goes | whether it is connected |
| `ctx.device.connected` | nothing | whether the PC is there |
| `ctx.data_dir` | nothing | the plugin's folder, on Core's computer and on the PC |
| `ctx.on_unload` | what to do when it is turned off: stop playing | a call at that moment |
| `ctx.send` | PC part: `{event: ...}` to Core's part | nothing |
| `ctx.on_message` | PC part: what to do with `{do: ...}` | the messages of Core's part |
| `ctx.on_disconnect` | PC part: stop playing | a call when Core is gone |
| `ctx.status` | PC part: the install's line and percent | nothing; the plugin's card shows it |
| `ctx.show_window` | PC part: the game's program | she sees that window while she plays |

## What leaves the computer

**While she plays, pictures of that PC's screen go to the Lumine 2 server**: yours, or the card rented on RunPod. The task in words goes there too. The body's thoughts come back and are read by her brain. The client is downloaded from GitHub; the rented card fetches Lumine 2, its weights and packages by itself.

## Permissions

| Permission | Why |
|---|---|
| `gpu`: `runpod` | to rent the card with the key kept in Core |
| `device`: `keyboard`, `mouse` | to play |
| `device`: `programs` | to start the Lumine 2 client |
| `device`: `downloads` | to fetch it |
| `network`: `github.com`, `codeload.github.com` | Lumine 2's code |
| `network`: `huggingface.co` | its weights |
| `network`: `runpod.io` | the rented card |
| `network`: `astral.sh` | uv, which installs its Python packages |

## Its data

On Core's computer `game-pod.json` in `~/.aiko/plugin-data/game-body/`: which card is rented, so that a restarted Core finds it and does not rent another. On the PC the Lumine 2 client. Removing the plugin deletes both and ends the card. The weights stay on your RunPod volume, if you have one.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `play_game` | `game`, `task` | `playing`: starting, or `reason` why not |
| `stop_playing` | none | `playing`: false |

**Buttons on its card**: install, stop, end the game server.

**Between its two parts**: `{do: ...}` from Core and `{event: ...}` from the PC, listed at the top of [`device/game_body_device/__init__.py`](device/game_body_device/__init__.py).

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/game-body -o /tmp/game-body.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/game-body/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/game-body/CASES.md).
