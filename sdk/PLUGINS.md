<!-- Generated from LastDragonb0rn/aisuka docs/PLUGINS.md by scripts/export_sdk.py. Do not edit. -->

# Plugins

A plugin adds to Aiko without touching the core: a sensor that feeds her
events, a processor in the voice pipeline, a tool she can call. This page is
for people writing one: the reference to every part of the SDK. To start,
follow the step-by-step guide
[Write a plugin](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/docs/WRITING.md)
and copy its `template/`.

What exists today: the SDK, the loader, the settings and profiles it reads,
the `.aiko` package format, the store and the plugin pages in the app, and
service providers: a plugin can be her voice, her ears or her search engine.

## Where plugins live

| Directory | What goes there |
|---|---|
| `server/plugins/` | Plugins that ship with the project (`chime`, the example) |
| `~/.aiko/plugins/` | Plugins you install. `$AIKO_HOME` moves the whole `~/.aiko` |

One plugin per subdirectory. A plugin is found when its directory has a
`plugin.toml`, and loaded only when it is enabled in the settings.

## Layout

```
my-plugin/
├── plugin.toml
└── server/
    └── my_plugin/
        └── __init__.py      # defines register(ctx), and optionally Config
└── client/                  # optional: a part of the hub, see "The client part"
    └── index.js
```

## The manifest

```toml
[plugin]
id = "twitch-chat"              # lowercase letters, digits, dashes
name = "Twitch chat"
version = "1.0.0"
author = "nazar"
description = "Reads Twitch chat to her."
aiko_api = ">=1.0,<2.0"       # the SDK versions this was written for
kind = "code"                   # or "declarative": data only, no entry.server
experimental = false            # true: the app labels it "Experimental" (SDK 1.7)

[entry]
server = "twitch_chat:register" # module:function, inside server/
client = "client/index.js"      # optional, an ES module the hub imports
device = "twitch_pc:register"   # optional, inside device/: runs on the app's PC (SDK 1.7)

[permissions]                   # shown before it is enabled; not enforced yet
network = ["irc.chat.twitch.tv"]
events = ["publish"]

[dependencies]
plugins = []                    # ids of plugins that must load first
python = ["humanize==4.11.0"]   # Python packages from PyPI, each pinned, the whole set

[data]                          # names inside ctx.data_dir (SDK 1.28), both optional
personal = ["library"]          # the person's own files: may stay when the plugin is removed
cache = ["models"]              # can be downloaded or made again: in no backup
later_gb = 8                    # what it offers to download after the install (SDK 1.29)

[game]                          # a game pack (SDK 1.31): `game.md` beside this file
names = ["Hades"]               # the games it is about, as their store writes them

[game.next_area]                # optional (SDK 1.37): the line on its map to the next area
map = [0.026, 0.046, 0.152, 0.269]  # the map's frame: left, top, right, bottom, in parts
player = [0.0885, 0.1574]           # where the line starts, in parts of a 16:9 picture
line = "orange"
frame = "white"                     # without this frame there is no map on the screen
north = "top"                       # SDK 1.38: the map does not turn with the player

[game.numbers.timer]                # optional (SDK 1.38); so are `closing` and `heading`
box = [0.0771, 0.2907, 0.1323, 0.3194]  # where it stands: left, top, right, bottom
count = 4                           # how many digits it always has; 0 = any
[game.numbers.timer.digits]
0 = "20 000000000007fe01fff8..."     # a sample of each digit: its width, then its rows
```

**Game pack.** A plugin with a `[game]` table brings `game.md`, a text about one
game for her hints while the person plays it (`companion/game_packs.py`): up to
six headings, `# Screen`, `# Remind`, `# Quiet`, `# Tactics`, since SDK 1.32
`# Start` (how to play by who is in the squad), 6,000 characters in all, and since
SDK 1.33 `# Record` (what to write down of a finished match, a line `- name: what it
is` for each thing), 1,500 more. Most packs need no code: `kind = "declarative"`. A text that cannot be
used fails the plugin with the reason on its card. Some games draw a line on the small map from
the player to the next safe area, and only while the player is outside it:
`[game.next_area]` says where, and Core finds it by its pixels
(`companion/vision/pointer.py`), since a model mostly does not see it. With `north` she
also says which way of the compass the area lies. `[game.numbers]` lets Core read three numbers by
their pixels (`companion/vision/digits.py`): `timer`, until the next area starts to close, `closing`,
what is there while it closes, and `heading`, the degrees the player looks to. Then she speaks of the
area in time and never while it closes, and says «ahead», «right», «behind» or «left». The manual, written for people
who do not program, is `docs/GAME_PACKS.md` of the aiko-plugins repository.

**Who runs in the sandbox.** The store's reviewed plugins and packages signed by a trusted key
run inside Core, every other installed one in the sandbox. That is noted in
`~/.aiko/plugin-sandbox.json` (`pluginhost/boxes.py`), outside the profiles and outside the
backup copies, so another profile or a restored one lets nothing out. A sandboxed plugin is
exported unsigned. Plugins from a backup copy start in the sandbox; the same version from the
store takes their place in a quiet moment. A package may hold only plain paths that stay inside
its folder on Windows too (`companion/safe_names.py`), no two names that differ in case alone,
and no compiled Python.

**Sandbox.** There, or with `sandbox: true` in its settings (`aiko.yaml` /
`~/.aiko`), the plugin runs in a Python process of its own
(`companion/pluginhost/sandbox/`): it can import `aiko.sdk` and its own
packages, never `companion`, and Core talks to it in JSON lines over the
process's stdin and stdout. Core registers stand-ins for what it brought: tools
(same names, parameters and descriptions), sensors and their `ctx.publish`
events, board widgets, command steps and triggers (`ctx.fire_trigger` asks
Core), buttons, apps, the status line, and settings (the plugin's own model
checks a change; `live` ones reach `on_settings_changed`). A call that fails
or a process that stopped comes back as an error. The process gets none of
Core's environment variables (no tokens or keys), only `AIKO_HOME` for
`ctx.data_dir`; what it prints goes to Core's log. Pipeline stages, voices,
ears, mood models, chat sources, web search and image providers run inside
her pipeline or hand Core objects, so they cannot be sandboxed: such a plugin
fails its load with "a sandboxed plugin cannot bring ...". A plugin
whose manifest asks for `characters`, `device`, `gpu`, `memory = ["notes"]`,
`screen`, `songs` or `speech` is not started either, and its card says to install it
from the store: Core hands those only to a reviewed plugin (roadmap 6.2.3).
Sandboxed plugins start side by side, one per processor core, up to eight.
A line of its log that begins with a level (`WARNING: ...`, or as `loguru` writes it) has that
level in Core's log; any other is INFO.

Limits (`sandbox/guard.py`, Python audit hooks, before the plugin's code
runs): it may connect only to the hosts in its manifest's `[permissions]
network` (`host` or `*.example.com`), and listen on none; read only Python
code (the standard library, installed packages, `aiko.sdk`, its own folder)
and its data folder, never the rest of Core's folder (`.env`); write,
rename and delete only in `ctx.data_dir` (its temporary files go to
`ctx.data_dir/.tmp`); start no other program and load no native library
through `ctypes`; and use at most 2 GB of memory (a POSIX limit, or a
Windows job object that also stops child processes and ends the plugin with
Core). Audit hooks do not stop compiled code (`cffi`, which comes with Core's
packages, gets past them: case R26), which is why the registry
refuses `native-code` plugins.

On Windows the system itself puts a wall around the process
(`sandbox/wall.py`): an AppContainer, one per plugin, no administrator needed.
Whatever the code calls, it reads only Python code, its own folder and its data,
writes only its data, reaches no credential store, and goes online only when its
manifest names a host. The wall knows no names of hosts: which ones, `guard.py`
alone holds. A plugin behind it reaches no server on the same computer
(`localhost`), whatever its manifest says. When the wall cannot be put up, the
plugin does not start. The first start of a sandboxed plugin takes longer: every
container is given the right to read Core's Python packages (noted in
`~/.aiko/sandbox-code.json`). On Linux and macOS there is no such wall yet.

One id has a place of its own: `vault` (`pluginhost/vault_place.py`, roadmap
E41). It always runs in its own process, never inside Core, with no network
whatever its manifest says, and the system's credential store is open to it, so
on Windows it stays outside the wall. It installs only from the store as an
official plugin; a file or a link with that id is refused, and a copy whose files
differ from what the store gave does not start. It may also read Core's logs, memory
and chats, never the files with its keys, to look whether a value was left there.
Its page alone is told in `request["from"]` which device opened it (`device`, `names`) and
whether over a protected way (`secure`). Core has no vault of its own: with the plugin turned off or removed no secret is given, and what was kept stays locked for the next time.

**Python packages.** `[dependencies] python` lists every package the plugin
needs that Core does not ship, its own dependencies included, each pinned
`name==version` (nothing is resolved). Core takes each as a wheel from PyPI,
checks the SHA-256 PyPI lists, and unpacks it into
`~/.aiko/plugin-deps/<id>/<version>/` before the plugin loads; nothing is
built and no install script runs, so a package without a wheel for the
machine fails the plugin with a clear error. That folder goes on the end of
`sys.path`: where Core has the same package, Core's copy is imported. An
update removes the folders of older versions. The store marks such a plugin
"Installs Python packages" (`companion/pluginhost/pydeps.py`).

A manifest with mistakes is reported with all of them at once.

## The code

A plugin imports from `aiko.sdk` only. `companion.*` is the implementation
and changes without notice.

The SDK is also its own package, `aiko-sdk`, so a plugin can be written and
tested without Aiko:

```
pip install aiko-sdk
```

That copy is generated from `server/aiko/` by `scripts/export_sdk.py`
(`python scripts/export_sdk.py ../aiko-plugins/sdk`, `--check` to see if it
is stale) and published on PyPI by aiko-plugins' `sdk-release.yml` when
its version changes; this page goes with it as `sdk/PLUGINS.md`. Nothing under `server/aiko/` may import `companion` at module
level; a call that needs Core says so (`RuntimeError: ... not running inside
Core`). `server/tests/test_sdk_standalone.py` runs the SDK with the core
blocked.

```python
from pydantic import Field

from aiko.sdk import PluginConfig, PluginContext, Priority, Sensor, Slot, live


class Config(PluginConfig):
    channel: str                                  # applied on restart
    min_gap_s: float = live(Field(20.0, ge=1.0))  # applied while she runs


class TwitchChatSensor(Sensor):
    async def run(self, ctx: PluginContext) -> None:
        async for msg in read_chat(ctx.config.channel):
            await ctx.publish(f"{msg.author}: {msg.text}", kind="message",
                              priority=Priority.LOW, ttl_s=30)


def register(ctx: PluginContext) -> None:
    ctx.add_sensor(TwitchChatSensor())
    ctx.add_stage(ProfanityFilter, slot=Slot.BEFORE_TTS)
    ctx.add_tool(read_last_donation)
    ctx.on_settings_changed(lambda config: ...)
```

Inside a tool, a tile or a job read `ctx.config` each time: a `live` setting
puts a new `Config` there, in the sandbox too, so a copy taken in `register`
goes stale.

**Where each call is described, by what you need.** "Sandbox" says whether it
works while nobody has reviewed the plugin.

| Call | Since SDK | Permission | Sandbox |
|---|---|---|---|
| `add_tool`, `add_sensor`, `publish`, `config` | 1.0 | - | yes |
| `add_widget`, `add_command_step`, `add_trigger`, `fire_trigger` | 1.5 | - | yes |
| `data_dir`, `set_status`, `add_button`, `on_unload`, `is_owner` | 1.7 | - | yes |
| `add_app` (`places` 1.16, `guests` 1.19) | 1.8 | - | yes |
| `add_game`, `speaker` | 1.10 | - | yes |
| `read_aloud` | 1.11 | - | yes |
| `tell_owner` | 1.14 | - | yes |
| `gendered` | 1.15 | - | yes |
| `add_job`, `start_job` | 1.17 | - | yes |
| `think` | 1.18 | `brain = ["think"]` | yes |
| `TableGame` (her own moves 1.24) | 1.21 | `brain = ["play"]` | yes |
| `choose_move` | 1.23 | `brain = ["play"]` | yes |
| `record_game` (`game_score` 1.26) | 1.25 | `memory = ["games"]` | yes |
| `received` with `aiko.send` in the page | 1.28 | - | yes |
| `open_app` | 1.28 | - | no |
| `add_stage`, voices, ears, mood models, search, pictures | 1.0-1.6 | - | no |
| `screen`, `watch`, `device`, `gpu`, `characters`, `notes`, `songs` | 1.7-1.30 | each its own | no |

What `register` can add:

- **`add_sensor(sensor)`**: a `Sensor` whose `run(ctx)` runs once, from the
  first conversation until the last one ends, and reports with
  `ctx.publish(...)`; each event goes to the newest live conversation, also
  from a plugin installed or updated while that conversation runs. A plugin
  with an app is heard in the conversation of the device that last used its
  page (the chess board on the tablet is talked about on the tablet), and a
  test call (`?remember=0`) hears plugins only when no real conversation
  runs. With a wake word on, an event still gets her reply while lines not
  meant for her wait for her name. Events
  go to the Director, so they obey the same rules as built-in ones about
  interrupting her and about staying fresh. A plugin that already picks its
  own moments to make her speak passes `paced=True` (SDK 1.9) and skips the
  Director's per-source debounce and per-minute budget.
  A sensor with `always = True` (SDK 1.14) runs from the plugin's load
  until it unloads, conversation or not: a watcher for when the owner steps
  away. With no conversation `ctx.publish` raises `RuntimeError`; use
  **`await ctx.tell_owner(text)`**, which speaks in a running conversation
  and otherwise writes the owner a private message in Discord or Telegram
  (short plain text in her language, one per minute per plugin, False when
  nobody could be told). The text goes out as written, with nothing in
  front, so write it as her line. A live check holds these messages
  (`POST /api/hub/plugin-messages/hold` with `minutes`): logged, never sent.
- **The character's gender** (SDK 1.15): the owner may switch to a male
  character (Jarvis), and Russian and Ukrainian mark gender in the past
  tense and on short adjectives. Write a line about the character once,
  with `{female|male}` choices, female first: `"ты {сама|сам} нажа{ла|л}"`,
  `"{она|он} загадывает"`. Core resolves them for the active character in
  `ctx.publish` and `ctx.tell_owner` text, in a game's title and pitch
  (`add_game`), and in the plugin's name and description in the store and
  in Settings → Plugins (`"{She|He} rolls dice"`), each time the text is
  used, so a profile switch needs no reload. For any other text, `aiko.sdk.gendered(text)` resolves the
  choices and `aiko.sdk.character_gender()` says `"female"` or `"male"`
  (`"female"` outside Core and in the sandbox, which cannot see Core: a
  sandboxed plugin leaves the choices in what it sends, and Core resolves
  them). aiko-plugins' tests fail on a gendered word in a plugin's string
  that is not such a choice (case D119).
- **`add_stage(factory, slot=..., priority=0)`**: a Pipecat `FrameProcessor`,
  built fresh for every session by calling `factory()`, inserted at a named
  slot. Higher priority goes first within a slot.
- **`add_tool(function)`**: a tool with the same contract as a built-in one:
  async, first parameter `params`, the docstring is what the model reads. A
  built-in tool of the same name wins.
- **`add_voiceprint_backend(name, factory)`**: another way of telling voices
  apart. `factory()` returns an `aiko.sdk.VoiceprintBackend`: a `model`
  name and one method, `embed(audio, sample_rate, num_channels)`, raw 16-bit
  PCM in and a unit-length vector (or None) out. It is called from a worker
  thread, so it may block. The user picks it by setting `identity_backend` to
  `name`. Enrolment, matching, the minimum turn length and filing memory by
  person stay in the core. Voices are stored under `model`, so changing what
  the vectors mean means changing `model` too.
- **`add_mood_model(name, factory)`**: another way for her mood to move.
  `factory(profile)` gets the persona's `aiko.sdk.MoodProfile` and returns
  an `aiko.sdk.MoodModel`: events in (`observe`), a valence/arousal state
  and per-person affinity out, plus a JSON `snapshot`/`restore`. The user
  picks it by setting `mood_backend` to `name`. Saving it, the line the model
  reads, the avatar and the hub stay in the core; see `docs/MOOD.md`.
- **`add_chat_source(name, factory)`**: no longer used. It offered a
  live-stream chat to read (SDK 1.3); Core stopped reading stream chat on
  2026-12-15 (no streams), so a source registered now is never started and
  the load logs a warning. The call stays so older plugins still load.
- **`add_tts_provider(name, factory)`**: another voice for her (SDK 1.4).
  `factory(voice, speed)` returns a Pipecat `TTSService`; the user picks it by
  setting `tts_provider` to `name`. Sentence splitting, stress, emotion tags
  and interruptions stay in the core. A name no loaded plugin offers falls
  back to the usual voice, with a warning in the log.
- **`add_stt_provider(name, factory)`**: other ears (SDK 1.4). `factory()`
  returns a Pipecat `STTService` that hears Russian; picked by setting
  `stt_engine` to `name`. VAD, turn-taking and voice prints stay in the core.
- **`add_web_search(name, search)`**: another engine behind her `web_search`
  tool (SDK 1.4). `await search(query, max_results)` returns a list of
  `{"title", "url", "snippet"}`; picked by setting `web_search_backend` to
  `name`. Only http(s) links are kept, and the results reach her with the
  same "strangers' words" note as the built-in search.
- **`add_widget(id, title, read, size="s")`**: a tile for the app's "Today"
  board (SDK 1.5). `await read()` returns any of `value` (big text),
  `caption` and `lines` (up to 8); the app polls it about once a minute and
  draws it in the board's own look. Words the person reads go in the app's
  languages too: `words = {"uk": {"value", "caption", "lines"}, "ru": ...}`
  beside the English ones, and the app shows its own language (a Core that
  does not know `words` shows the English). The languages are `en`, `uk`, `ru`,
  `es` and `ja`, here and in every title; one that is missing shows the English.
  A tile cannot be refreshed sooner than the app asks, so say "within a
  minute" to the person. `title` is a string or a dict by language. The person adds it from "Add a widget"; Core cuts
  what a tile cannot hold.
- **`add_command_step(name, label, run, hint="")`**: a kind of step for the
  owner's commands (SDK 1.5), saved as `<plugin id>.<name>`. `run(value)`
  gets the value with `{time}` and the rest filled in, runs in a worker
  thread, and returns what was done; an exception stops the command and is
  reported like a built-in step's.
- **`add_trigger(name, label)`** and **`await fire_trigger(name)`**: something
  that starts the owner's commands (SDK 1.5). The command editor offers it as
  "Also starts when"; `fire_trigger` runs every enabled command set to it and
  returns their results.
- **`add_image_provider(name, draw)`**: another way for her to draw pictures
  (SDK 1.6). `await draw(prompt, width, height)` returns PNG, JPEG or WebP
  bytes; the prompt is English. Picked by setting `image_provider` to
  `name`; with `auto` (the default) the first plugin provider wins over the
  built-in Pollinations. Saving to her folder, showing it in the app and
  sending it in chat stay in the core.
- **`on_settings_changed(listener)`**: called with the new `Config` when a
  `live` setting changes.

SDK 1.7 adds what a plugin needs to act on the PC you sit at and to rent a
GPU, and a card in the app:

- **`ctx.screen.look()`**: a screenshot of the PC with the desktop app (or of
  Core's own screen), as a `Shot` (`jpeg`, `width`, `height`), or None with
  `ctx.screen.blind` saying why (no PC lent, the screen kept private).
  Needs `screen = ["look"]` under `[permissions]`.
- **`ctx.screen.click(x, y)`** (SDK 1.13): left-click the point at fractions
  (x, y) of the last picture, within 15 s of it. Her hands do it (roadmap
  A1): logged, shown on the badge, refused while her hands are stopped or an
  off-limits program is in front; False with `blind` saying why. Needs
  `screen = ["look", "click"]`; the store says «Clicks on the screen».
- **`ctx.device`**: the plugin's part on the PC with the desktop app (below).
  `await ctx.device.send(data)` (raises `DeviceUnavailable` when that PC is
  not there), `on_message(listener)`, `on_connection(listener)`,
  `connected`, `pc_name`, `status`. Needs `entry.device`.
- **`ctx.gpu`**: Runpod pods on the person's own key (`GpuPods`: `create`,
  `get`, `exec`, `terminate`, `proxy_url`, `available()`, and `defaults`:
  the cloud, the volume mount, a folder of the plugin's own on it, and the
  heartbeat/watchdog her voice pods use). Needs `gpu = ["runpod"]`.
  SDK 1.39 adds `stop` and `resume` (a pod that is kept), `types()` (what can
  be rented: `id`, `name`, `gb`, `price` an hour) and `account()` (`balance`);
  a key Runpod refuses raises `GpuKeyRefused`. With `gpu = ["runpod",
  "account"]` the plugin's page may take the key: `set_key(key)` checks it with
  Runpod and keeps it in the system's credential store, `forget_key()` deletes
  it. No call ever gives the key back.
- **`ctx.speech`** (SDK 1.39, `speech = ["serve"]`): her hearing and voice on a
  computer the plugin brings, rented or your own. The server there speaks the
  OpenAI audio API (`/v1/audio/transcriptions`, and `/v1/audio/speech` with raw
  16-bit PCM).
  - `claim("hearing", "voice")` in `register`: what may live there. It applies
    from the next conversation.
  - `serve(url, key, hearing=..., voice=..., speaker="")`: the server answers;
    she uses it from the next phrase, also in a conversation that is open. Name
    the models by their `id` in `models`, and Settings shows their names.
  - `stop()`: she is back at home from the next phrase. Call it before the
    computer goes away.
  - `models`: what could hear and speak the language she is spoken to in now,
    best first, from the app's own catalogue (`id`, `part`, `name`, `author`,
    `url`, `licence`, `vram_gb`). Offer only these, and look again when the
    language changes.
  - `wanted`: what is chosen at home (`hearing`, `language`, `voice`, `cloned`,
    and `names` as a person reads them).
  - `voice_packs()`: her cloned voices as a gzipped tar. They are recordings:
    only for a server of the person's own.
  - `on_visitor(listener)`: somebody came to talk (not in quiet hours, not a
    test call); `talking`: how many conversations are open, to turn off what
    costs money when nobody talks.

  Store only: in the sandbox such a plugin does not start. The store's Runpod
  plugin is the example.
- **`set_status(text, progress=None, error=False)`**: one line on the
  plugin's card in the app, with an optional bar (0..1). `text` is a string
  or `{"en", "uk", "ru"}`.
- **`add_button(name, label, run)`**: a button on the card; `await run()`
  returns the line the app shows after the press.
- **`ctx.data_dir`**: `~/.aiko/plugin-data/<id>/`, kept across updates and
  while the plugin is off, deleted when it is removed (but `[data] personal`,
  if the person keeps what is theirs). Keep everything there: caches of the
  programs you start too, or removal cannot find them.
- **`on_unload(listener)`**: called when Core unloads the plugin (turned
  off, removed, reloaded).
- **`aiko.sdk.is_owner(params)`**: whether the person behind a tool call is
  the owner (`CHAT_OWNERS`, or the owner's app); for tools that must not be
  anyone's. In the sandbox Core sends its answer with the call (case R35; a
  Core older than 2027-01-01 always said False there).

Calling `screen`, `gpu` or `device` without its permission raises
`PermissionError`, so a plugin cannot reach for more than the app showed.

SDK 1.8 lets a plugin bring an app of its own into the Aiko app:

- **`add_app(app_id, title, page, call)`**: `page` is one self-contained
  HTML page; the app lists it under **Apps** (a grid button in the top bar,
  shown only when some plugin has an app) and shows it full screen in a
  sandboxed frame. The page reaches nothing but its plugin, and a
  Content-Security-Policy in the frame enforces it: `connect-src blob: data:` (only what the page holds itself) cuts
  the page's own `fetch`, WebSocket and remote images, so it cannot send or
  leak anything over the network (`data:` and `blob:` stay, for a board that
  builds an image or a worker in the page; a plugin's own online access is its
  Core-side process, behind its permissions). A CSP inside the page cannot stop
  the page navigating itself out (`location = 'https://…?secret'`), so the app
  itself carries `frame-src 'none'` (in `shell/index.html`): a nested frame may
  load no URL, and when a page tries, the app reloads it so it keeps working
  (D352). A page that navigates *during its own load* fires only the error
  page's one load event, which the app would mistake for the page's own, so
  after each load the app pings the frame's bridge: the real page answers, the
  error page cannot, and a silent frame is reloaded like any other navigation
  (D355). Two more egress paths escape a CSP and are closed by a guard script,
  first in the head, instead (D350): **WebRTC** (`connect-src` does not govern
  ICE, so a page could point `RTCPeerConnection` at a TURN server and smuggle
  data in its `username`) is removed. Deleting it in this window is not enough —
  a page can nest its own `<iframe srcdoc="<script>…">`, whose window has a
  fresh `RTCPeerConnection`, and neither `frame-src 'none'` nor the sandbox
  stops that frame's script — so the guard also **removes every nested browsing
  context** (`iframe`, `frame`, `object`, `embed`) the page adds, before its
  script runs (D354). It likewise strips **resource-hint `<link>`s**
  (`preconnect`, `dns-prefetch`, `prefetch`, `preload`, `modulepreload`), which
  open a connection to an address the CSP would refuse, matching each `rel`
  token, following shadow roots, and watching `rel` set after insertion.
  *Residual (D354):* a resource hint is best-effort — the browser starts the
  connection the moment the hint is parsed, before the observer can remove the
  element, so a page can still cause one lookup of an attacker-chosen host
  (e.g. `<data>.evil.example`), a low-bandwidth DNS channel no page-level code
  can close. The WebView/native layer must block the plugin frame's outbound
  requests to shut it fully; tracked as an open question for the plugin sandbox
  (E41). A frame cannot hide in shadow DOM either: the guard forces every
  `attachShadow` open, routes `setHTMLUnsafe`, `parseHTMLUnsafe` and a
  `<template shadowrootmode=closed>` through the same opening, matches a prefixed
  `x:iframe` (made with `createElementNS`) by its `localName`, and captures the
  browser's own `remove`, `removeChild` and `querySelectorAll` before any plugin
  code runs so a plugin cannot neuter the walk; it also gives each shadow root
  its own observer and observes the document node, so a mutation inside a shadow
  or replacing `<html>` wholesale does not escape it (D357, D375). `await
  aiko.call({...})` goes to `await call(request)` on Core (`POST
  /api/hub/plugins/apps/<plugin>.<id>/call`, 64 KB each way, 10 s), and
  `aiko.lang` is `en`, `uk`, `ru`, `es` or `ja`, and `aiko.character` is `{body, orb}`:
  whether the active character has a body (Jarvis has only his orb) and
  the orb's colour. `await aiko.avatar()` gives the active character's
  VRM file (an ArrayBuffer, the one the main screen shows), or null when
  she has no body or none is set; an app older than this has no
  `aiko.avatar`, so check for it first. The chess and checkers boards wear
  it as her little player. The theme's colours are on `:root` as
  `--ground`, `--panel`, `--line`, `--text`, `--muted`, `--accent`, `--ok`,
  `--danger`. Her orb floats over a corner, so the app keeps an empty strip
  under the page. A page with a wide layout can take that strip over: put
  `<meta name="aiko-room" content="own">` in its `<head>`, and in a window
  1000 px wide or more the page reaches the edge and gets the orb's height
  as `--aiko-room` to leave under its last row (`var(--aiko-room, 0px)`: an
  older app has no such value and keeps its strip; case D396). To let her
  see what happens there, the plugin publishes it
  (a `Sensor` keeps `ctx.publish` working while a conversation runs).
  `request["from"]["here"]` (SDK 1.27) is True only when the page runs in
  the app on Core's own PC (a loopback request from the app), never from a
  phone or a friend: keep anything that changes that PC, such as installing
  a program, to it (case C168). `aiko.open(url)` asks the app to open an
  `https://` page in the browser (a sign-up, terms or download page; the
  frame cannot open anything itself; case D224). An app older than this has
  no `aiko.open`, so check for it and show the address instead.
- **All of `window.aiko` in a page**: `lang`, `character`, `call(request)`,
  `avatar()`, `open(url)`, `send(file)`, `close()` (above and under SDK 1.28);
  `home(request)`, at a friend's table the same plugin on the friend's own
  Core (SDK 1.19); `table`, `{guest, companion, alone}`: whether the page is
  open at a friend's table, whether the friend's companion came along, and
  whether the person is alone with their own companion, so a game may seat both and
  skip the lobby; `kept` and `keep(key, value)`, short strings the app keeps
  for this page on this device, since `localStorage` throws in the frame.
  Check that one exists before you use it: an older app may lack it.

- **Places she can point at** (SDK 1.16): `add_app(..., places={"new_game":
  {"en": "New game", "ru": "Новая партия"}})`, and the same name on the
  element in the page, `<button data-aiko="new_game">`. Asked where to
  start a new game, she opens the app and that element glows softly for a
  few seconds with her words beside it; a touch puts it out. Pointing never
  presses anything.

- **Jobs** (SDK 1.17): `ctx.add_job(name, run, daily="04:00")` (or
  `every_s=3600`, `days=[0, 1, 2, 3, 4]`) puts `await run({})` on Core's
  one job scheduler: it survives restarts, shows in the app's job list and
  is taken off when the plugin is turned off or removed. A job with no
  clock runs only when `await ctx.start_job(name, {"book": "x"},
  delay_s=0)` asks, in the background, with that data (JSON, 4 KB at most);
  it returns the job's number. `heavy=True` waits while she is talking or
  answering and runs one at a time with Core's other heavy jobs, so long
  work never slows her conversation. `run` returns a short line on how it
  went; an error marks the run failed. Works in the sandbox too.

- **Her brain for a text task** (SDK 1.18, `[permissions] brain =
  ["think"]`): `await ctx.think("Sum up what was heard: ...")` returns the
  answer of a one-shot call of its own, never in a conversation's context
  (`as_her=True` answers as her character, otherwise a plain assistant). It
  waits while anyone is talking, runs one at a time, and a plugin gets 30
  requests an hour (32,000 characters in, 4,000 out). Best from a `heavy`
  job. Works in the sandbox too.

- **Her own move in a game** (SDK 1.23, `[permissions] brain = ["play"]`):
  `await ctx.choose_move("шахматы", position, legal_moves, plan=plan,
  difficulty="hard")` asks her model for her move in a board or card game
  (roadmap 6.5.5: she plays herself). `position` is what a player at the
  table can see, as text; the answer is `{"move": <one of legal_moves>,
  "plan": <her short plan>}`. Keep the plan and pass it back next turn so
  she leads a strategy. It never waits for a pause in the talk, has a game
  quota of its own (240 moves an hour), retries once when her answer is not
  a legal move, and returns `None` when her brain is out (limit, error, no
  answer in 20 s) or she chose badly twice: then the plugin's engine moves
  and the page says the engine moved for her. Works in the sandbox too.

- **Her own moves at a table** (SDK 1.24): a `TableGame` asks her model
  for every move of her seat through `ctx.choose_move`. It lists the moves
  with `options(seat, legal)` (the default reads `{"pass": True}`, lists of
  dicts, cells and cards, and gives up on anything else so she is never
  offered only part of what she may do), names them with `label(move)`, and
  shows her `position(view, seat)` plus the class's `rules_hint`. One
  possible move is made without asking; `bot_move` runs only when her brain
  is out, and `state()["engine_moved"]` tells the page. Her plan per seat
  is kept in `plans` and she hears it with the news of her moves. With her
  brain in use her moves run in the background: a call answers at once,
  waiting on her, and the page's poll shows her moves (`settled()` waits
  for them in tests).

- **Who won, for the players' ratings** (SDK 1.25, permission
  `memory = ["games"]`): `await ctx.record_game(game, players)` keeps one
  finished game in Core's own memory, each seat as `{"name", "role",
  "outcome"}` (role `owner`, `her`, `friend`, `companion`; outcome `win`,
  `loss`, `draw`). Core finds the person behind the owner's seat and a
  friend's (by name or alias). A `TableGame` does it by itself once
  `finished()` turns true, when its `outcome()` returns `{seat: outcome}`
  (the default None keeps nothing). The hub shows a person's record at
  `GET /api/hub/games/score?person=<id>` (hers with `?her=1`) and the last
  games at `/api/hub/games/recent`; the app's Rating tab reads
  `/api/hub/games/rating` (every side with its score, and the last 300 games).
- **On which tab of Apps an app stands** follows from what its plugin does:
  one that friends can join (`guests=True`), that keeps results
  (`memory = ["games"]`) or that adds a voice game is a game; one that sees the
  PC's screen (`screen = ["source"]` or `["watch"]`) is a help in games on the
  PC, on the same Games tab; any other is on the Apps tab. A game added with
  `ctx.add_game` and no app is listed among the games by voice.
- **A table survives a Core restart**: a `TableGame` keeps its table (the
  seats, the game, her plans) in `data_dir/table-<game>.pickle` (one file per game) after every change
  and takes it back on its first call after Core starts again, then plays
  her move if it was hers. A table kept by other code (the plugin was
  updated) is not taken back: the game starts fresh. Nor is one nobody
  touched for a day (`LEFT_AFTER_S`): that game was left. Fields holding Core's
  handles, locks, tasks and functions are never kept.
- **The host ends a game**: `TableGame` answers `{"op": "end"}` from the
  owner by stopping a game nobody will finish; nobody wins, nothing is
  recorded, and everybody stays seated so a friend can join. `can_end` in
  the state says when a page may offer it (absent on an older Core).
- **The score before and after a game** (SDK 1.26, same permission):
  `await ctx.game_score(game)` returns `{"owner", "her", "draws"}`, the
  owner's games against her in this plugin's `game` (friends left out). A
  `TableGame` asks once on its first call and again after each kept
  result, puts it in its state as `score` (None on an older Core) for the
  page's lobby, and tells her at the start of a one-against-one game with
  the owner, so she can bring it up.

A page with code of its own keeps its source in the plugin's `page/` folder,
with a `package.json` whose `build` script writes the one built HTML file
into `server/` (the registry's release workflow runs it before packing). The
chess plugin's 3D board (`official/chess/page` in the plugin registry,
three.js) is the example: her mini self (or Jarvis's orb) and the person's
walk to a piece, carry it over their heads and set it down, cheer after a
capture, and an "Animations" switch makes pieces hop across instead. She is
told every move, but asked to speak only about checks, big captures, the end
of a game and now and then an ordinary move.

SDK 1.28 is for plugins that work on the person's files, and for singing
(roadmap E24, the official `singing` plugin uses all of it):

- **A file from the page**: `const sent = await aiko.send(file)` in the page
  gives `{file, name, size}` (200 MB at most); pass `sent.file` to your
  plugin with `aiko.call` and take the path with `ctx.received(name)`. Move
  or delete it: what is left is deleted after a day. `aiko.close()` closes a
  page that lies over another screen.
- **`await ctx.open_app(params, app_id, place="", words="")`** in a tool opens
  the plugin's own page in the app the person talks from, with one of its
  `places` lit up. `{"opened": True}`, or `{"error": ...}` where there is no
  app (Discord, a speaker): then she says the way in words.
- **`add_app(..., shelf="songs")`** puts the page on the Songs screen, first
  in the list of songs, instead of the Apps list. The app shows songs only
  while some plugin that is on has a page there.
- **`ctx.songs`** (`[permissions] songs = ["sing"]`): `await sing(params,
  song="")` and `await stop(params)` from a tool; `voice()`, the current
  character's voice with a calm sample of it; `knows(title, artist,
  voice=...)`; `add(path, title=..., artist=..., voice=...)` puts a finished
  recording into her library and never replaces one; `learning([...])` shows
  songs on their way in the list. A song file sent in the app's chat goes to
  the page's plugin, and she is told its name for `ctx.received`. Core only,
  not in the sandbox.

SDK 1.29 is for plugins with a big download. A plugin installs small and
works at once; the big part is a second step the person agrees to, never a
surprise:

- **`[data] later_gb = 8`** in the manifest: the store says before the install
  that about 8 GB more will be offered.
- **`add_app("models", title, page, call, shelf="setup")`** with
  **`ctx.set_next_step("models")`**: the app opens this page right after the
  install (and after the update that brought the step), and keeps a button
  with its title on the plugin's card until `ctx.set_next_step("")`. Give the
  page a «Later» that calls `aiko.close()`. Show the progress with
  `ctx.set_status(..., progress=...)`: the card draws it.
- **`ctx.disks()`** lists the disks of Core's computer (`path`, `free`,
  `total`, `home`), and **`ctx.place_cache(name, disk)`** keeps a download on
  the one the person chose; **`ctx.cache_dir(name)`** says where it is. Core
  makes the folder and deletes it with the plugin. A disk may be away: check
  the folder before use. In the sandbox `disks()` is empty and `cache_dir` is
  `data_dir/<name>`.

SDK 1.30 lets a plugin's part on the app's PC give her a picture of its own
(`[permissions] screen = ["source"]`), for example a game through OBS:

- **`source = ctx.add_picture_source("obs", "OBS", read)`** in the device
  part's `register`: the picture joins the list «What she sees». `read(width)`
  returns it as JPEG or PNG bytes, no wider than that, or raises
  `aiko.device.NoPicture("why")`. It is called from another thread and every
  look waits for it: answer within a second.
- **`await source.show()`** makes it what she sees, **`await source.hide()`**
  brings back what the person had chosen. Show it only when they asked for it;
  a choice they made since is left alone.
- While it is chosen, all her looks take it, `ctx.screen.look()` too, and no
  picture of the screen is taken. When it fails or the plugin is gone she sees
  nothing, never the screen instead. Nobody can click on it. A PC kept to some
  games (`--only`) does not offer it.

The same version has **`ctx.watch`** (`[permissions] screen = ["watch"]`) for
a plugin that knows which game is on and when something happened in it:

- **`await start(game, params=params)`** has her watch this game; the answer
  is "" or why not (her eyes are off). `await stop()`; `game` says what she
  watches now, and `ready` whether her eyes are on at all.
- **`await moment([(jpeg, seconds_ago), ...])`** shows her what has just
  happened, one to four pictures, oldest first, the last one about 1920 wide.
  True means she said something. What is worth a word, how often and when to
  keep quiet stays Core's, the same for every game (`docs/COMMENTARY.md`);
  while she could not speak the model is not even asked. She also looks from
  time to time by herself.
- **`ctx.on_match(listener)`** (SDK 1.33) tells the plugin of every match she saw
  to its results: a `Match` with `game`, `result` (one phrase), `ended`, `minutes`
  and `fields`, the things the game's pack names under `# Record` («map», «place»).
  What nobody could read is not there, and no player's name is. It costs one short
  question to the model after a match, asked only while somebody listens. The
  official «Watches you play» keeps its journal of matches with it.
- **`ctx.add_match_past(past)`** (SDK 1.34) lets the plugin that keeps matches say what
  they show as a new one begins. `past(game, known)` gets what is known by then
  (`map`, `mode`, `squad`) and answers at once with a few short lines of facts it has
  counted itself, or "" when there are too few matches. She may put one into her plan.
- **`ctx.on_watch_request(starter)`** (SDK 1.36) takes over when she is asked to watch a
  game and called Core's own `watch_game`, which only takes screenshots.
  `await starter(params, game)` starts the plugin's picture and returns what to answer
  her, or None when it cannot watch now: then Core watches its own way.
- **`ctx.vault.serve(handler)`** (SDK 1.35) is for the plugin `vault` alone; for any other
  `ctx.vault` raises. Core asks `await handler({"op": ..., ...})` and gets a dict back;
  the operations are in `vault-plugin/server/aiko_vault/service.py`. `ctx.vault.names` is
  the list of the secrets' names, the one file in Core's folder that it may write; `ctx.vault.look_in`
  lists the folders of Core's it may read.
- **`talk`** and **`await set_talk("rare")`**: how much she talks in games
  (`rare`, `normal`, `often`, `commentary`), the person's own setting.

SDK 1.10 is for voice party games she hosts (roadmap E18):

- **`add_game(game_id, title, pitch, *, min_players=1, max_players=8)`**:
  the game joins Core's built-in `party_games` tool, which she calls when
  someone says "let's play something"; she offers the installed games by
  title and pitch and starts the chosen one with the plugin's own tools
  (rules, turns, score and the winner live in the plugin). With any game
  installed, "voice games" joins the list of things she says she can do.
- **`speaker(params)`** in a tool gives a `Speaker(key, name, sure)`: who
  said it, told by voice or by account in a Discord voice channel, the
  owner in the app. A game keys scores by `key`; when `sure` is False it
  asks who answered. Sandboxed plugins get it too: Core sends it with the
  call.

SDK 1.11 lets a tool make her read a long text aloud (roadmap E20):
`return read_aloud(text, key=..., start=..., title=...)` from
`aiko.sdk` as the tool's result (`continue_reading()` and `stop_reading()`
likewise). Core reads it a few sentences at a time after her reply, stops
when anyone talks (the cut-off piece is read again on "continue"), and
keeps the place per `key` in `~/.aiko/reading.json` (`place(key)` reads it
back). The text never enters
her context; she only learns that reading started. Works in the sandbox.

SDK 1.12 lets a plugin bring characters and notes (roadmap E22):

- **`ctx.characters`** (`[permissions] characters = ["add"]`):
  `add(id, name=..., instruction=..., greeting=..., aliases=..., gender=...,
  source=...)` writes a persona of the person's own built on Aiko's
  (`~/.aiko/persona/<id>.yaml` with `extends: aiko`: every technical prompt
  stays hers, only who she is changes) and a profile `<id>` that picks it.
  Adding the same id again updates it; `remove(id)` and `list()` reach only
  the plugin's own characters, never a bundled one or one the person wrote.
  The character has no body until an avatar is added for it.
  SDK 1.40 adds `voice=` (a home voice: `ru_f1`-`ru_f3`, `ru_m1`, `ru_m2`,
  `ru_m5`, `eng_m4`), `orb=` (`#rrggbb`) and `bundled=True` for a character
  your plugin ships: call `add` in `register` at every load. Core writes it
  once and again when your text changes, but never over the person's own
  changes, and one they deleted stays deleted (`add` then returns `{}`) until
  the plugin is installed again. Removing the plugin leaves the character
  unless the person says to delete their things too; if it was the active one,
  the default character takes over. Her name is heard by Core; there is no
  wake word model on the device for it. Worked example:
  `official/dark-lord` in the plugin registry.
- **`ctx.notes`** (`[permissions] memory = ["notes"]`): `add(text,
  keywords)` adds a keyword note (E10) she is reminded of when a keyword
  comes up; `remove(id)` only the plugin's own.

Both work inside Core only, not in the sandbox.

The pipeline's skeleton belongs to the core. Plugins get these slots, in
pipeline order:

| Slot | Sees |
|---|---|
| `AFTER_INPUT` | raw audio from the transport |
| `AFTER_STT` | transcriptions, before they join the context |
| `BEFORE_LLM` | the aggregated context |
| `AFTER_LLM` | the model's text, before emotion tags are taken out |
| `BEFORE_TTS` | the text about to be spoken |
| `AFTER_OUTPUT` | what was played, before the turn is recorded |

A plugin that fails anywhere (bad manifest, wrong API version, import error,
invalid settings, an exception in `register`) is marked failed with the
reason, and everything else loads without it.

## Settings and profiles

Three YAML files, all safe to edit by hand:

| File | Holds | Written by the app |
|---|---|---|
| `server/aiko.yaml` | the defaults | never |
| `~/.aiko/profiles/<name>.yaml` | what one profile changes | yes, and comments in it are lost |
| `~/.aiko/preferences.yaml` | which profile is active | yes |

Each has the same shape:

```yaml
settings:               # core settings by field name, see companion/config.py
  llm_base_url: http://192.168.1.20:1234/v1
plugins:
  twitch-chat:
    enabled: true
    channel: nazar
```

From strongest to weakest: environment variables and `.env`, the active
profile, `aiko.yaml`, the defaults in code. Secrets belong in `.env`, not in
a profile you might share.

A plugin setting marked `live(...)` takes effect at once. Any other setting,
core or plugin, is saved straight away and used from the next session: press
"Apply now" in the hub (it reloads settings and plugins and reconnects), or
restart the bot.

## Trying the example

`server/plugins/chime` is a small working plugin: a sensor that tells her when
another stretch of time has passed, a tool that says when the next one is due,
and a setting that changes live. Turn it on in your profile:

```yaml
# ~/.aiko/profiles/default.yaml
plugins:
  chime:
    enabled: true
    every_minutes: 30
```

and look for `Plugins: chime (loaded)` when the bot starts.

## The hub

The hub was a panel in the old web client, deleted on 2026-12-15; the same
`/api/hub` routes now serve the app's Settings (Plugins, profiles, the
store). From it you can:

- see every plugin found, whether it loaded, and why not;
- turn a plugin on or off, and change its settings, each labelled "applies at
  once" or "applies on reconnect";
- install a `.aiko` file, after a preview of who signed it, what it asks
  for, and whether it carries code; it is installed turned off;
- export a plugin as a `.aiko` file, signed with your key;
- create, copy, switch and delete profiles, and change core settings (secrets
  are never shown or written there);
- open the panels plugins add (see below).

It talks to the bot's own server under `/api/hub`. Because that API installs
code, not everyone may call it:

- **On the machine the bot runs on, the hub opens without a token**, in the
  a browser at `http://localhost:5173`. The server
  lets a request in when it comes over loopback, is addressed to `localhost`,
  `127.0.0.1` or `[::1]`, and comes from one of the app's own origins: the
  Vite dev server (`:5173`, or `:4173` for `vite preview`), the desktop shell
  (`tauri://localhost`, `http://tauri.localhost`), or the bot's own server.
  Other web pages open in the same browser can send requests to `localhost`
  too, but they carry their own `Origin` and are refused; so is a
  DNS-rebinding page, whose `Host` is its own name.
- **From anywhere else it needs the token**: a client on another machine, or
  anything that reaches the bot through a proxy. The bot writes the token to
  `~/.aiko/hub-token` when it starts; paste its contents once when the hub
  asks.

If you serve the client from an origin not listed above (Vite moved to
`:5174` because `:5173` was busy, say), add it to `AIKO_HUB_ORIGINS`,
comma-separated: `AIKO_HUB_ORIGINS=http://localhost:5174`.

## The .aiko package

A `.aiko` file is a zip of the plugin directory plus a `SIGNATURE` file: an
Ed25519 signature over the hash of every file in it. Pack and check one with:

```bash
cd server
uv run python -m companion.pluginhost pack plugins/chime          # chime-1.0.0.aiko
uv run python -m companion.pluginhost inspect chime-1.0.0.aiko  # who signed it, what it asks for
uv run python -m companion.pluginhost key                         # your public key
```

The first `pack` makes your key in `~/.aiko/signing_key`. A package is
**trusted** when its key is in `~/.aiko/trusted_keys/` (one `*.pub` file
each, the text `key` prints), **unknown key** when it is signed by someone
else, **unsigned**, or **invalid** when a file was changed after signing. An
invalid package is refused; the other three install, with the trust shown
first. Unpacking refuses absolute paths, `..`, links, and archives that are
too large.

## The store

The app's Settings has a **Plugins** page with two tabs: **Store**, ready
plugins as a grid of cards with a search box, shelves (Games, Fun, Useful,
Controls the PC, Other, each with its count), "Verified only" and an order
(most liked first, or by name); and **Installed**, the plugins this Core has
(on and off, their settings, remove) and a plugin from a link.

- **The store** is the plugin registry, the public repository
  [LastDragonb0rn/aiko-plugins](https://github.com/LastDragonb0rn/aiko-plugins).
  It hosts no plugin bytes: each listed version names a package on a GitHub
  release of the plugin's own repository and pins its SHA-256 and size. Every
  package is built and attested by the registry's shared release workflow.
  The registry's generated list is signed (Ed25519) and served in parts at
  `https://lastdragonb0rn.github.io/aiko-plugins/v2/root.json`
  (`PLUGIN_CATALOG_URL`): the small root names each part by its SHA-256, and
  Core downloads only the parts it does not have. The same list in one file,
  `v1/index.json`, is for older Cores; Core reads that format too.
- **What Core checks** (`companion/pluginhost/store_index.py`, `store.py`): the
  root or the index carries a signature by a key in `REGISTRY_KEYS`; its `serial` is not older than one
  already accepted (`~/.aiko/plugin-registry.json` keeps the last good one,
  `plugin-registry-parts/` its parts); a part has the hash the root names; a package has the listed size and hash. Of each plugin it offers
  the newest release whose `aiko_api` its SDK satisfies. Offline, it uses the
  last good index, then the copy it ships with (`server/catalog/index.json`
  and its packages; `PLUGIN_CATALOG_URL=off` goes straight there).
- **Shelves**: each listing's `category` in its `plugin.json` (`games`,
  `fun`, `useful`, `pc`, `other`; none or anything else is `other`), passed
  through the index and `GET plugins/store`.
- **Revoked versions** (the registry's `revocations.json`) are not offered,
  and the loader refuses to run one that is installed ("withdrawn from the
  plugin store: <reason>"). Core reads the index at start and every 6 hours,
  so a revocation arrives without the store being opened.
- **Labels**: a shield on each store plugin. *Verified* (green): official, or
  a reviewed version. *Not reviewed* (yellow): nobody from Aiko has read this
  version. *Risky* (red): not reviewed, and it has a PC part or the
  registry's code scan found something (`findings`: `runs-programs`,
  `dynamic-code`, `native-code`, `undeclared-network`). Chips show what it can
  do (its PC part, screen, RunPod, internet, each finding). A yellow or red
  plugin installs only after the person ticks "I install this plugin at my
  own risk…"; an experimental plugin or one with a PC part also asks once
  (saying yes in the desktop app turns on "Let her use this PC"). An update
  that asks for more than the installed version had (`new_permissions` in
  `GET plugins/store`) is confirmed again. A fresh install turns the plugin
  on; an update keeps it on or off as the owner left it (case D117).
- **Ratings**: each listed plugin has one discussion on the registry (its
  Announcements category). A vote is a 👍 or 👎 on it, a review a comment; the
  app's "Rate" opens it in the browser, so GitHub handles the sign-in and
  Core sends nothing. Every 6 hours the registry counts the votes (without
  the plugin owner's own, bots, accounts younger than 30 days; Aiko's
  developers, the registry's `maintainers`, always count, and their 👍 sets
  `endorsed`, shown as "Approved by Aiko's developer" on a community plugin) into
  `v1/ratings.json` beside the index, signed by the same keys under the
  context `aiko.registry.ratings/1`. Core reads it with the store
  (`Catalog.ratings()`) and adds `rating` to each `GET plugins/store` entry:
  `up`, `down`, `votes`, `percent` (null below 5 votes, shown as "Few
  ratings yet"), `comments`, `downloads` (approximate: the release counter)
  `url` and `endorsed`. A missing or badly signed file means no rating lines, never an
  error.
- **A link** is any https address of a `.aiko` file. Core downloads it and
  the app shows who signed it and what it asks for; pressing Install installs
  those same bytes (Core checks the hash it showed) and turns it on.
- **Remove** deletes a plugin from `~/.aiko/plugins/` with everything it
  brought: settings, `ctx.data_dir`, Python packages, jobs, its part and data
  on the app's PC, pods it left running. `GET plugins/{id}/removal` says how
  much goes and what is the person's own; `DELETE plugins/{id}?keep=true` (the
  default) leaves the latter. Turning a plugin off deletes nothing.
  Plugins that ship with Aiko can only be turned off.

Routes, all under `/api/hub` and behind the hub token: `GET plugins/store`,
`POST plugins/store/{id}/install`, `POST plugins/link/inspect`,
`POST plugins/link/install`, `GET plugins/{id}/removal`,
`DELETE plugins/{id}?keep=`,
`POST plugins/{id}/buttons/{name}`. `GET plugins` gives each plugin's
`experimental`, `live` (its status line), `buttons` and `device` (whether its
PC part is connected, and that part's line).

### Putting a plugin in the store

The registry's README has the steps: a public repository, a release made by
the shared workflow (`plugin-release.yml`), then a pull request to the
registry with the listing `aiko-registry ingest` writes (names and
descriptions in English, Ukrainian and Russian). Aiko's own plugins live in
the registry's `official/` folder: bump `version` in a plugin's `plugin.toml`
there and merge, and the registry releases and lists it by itself. Their
tests run from this checkout:
`cd server && PYTHONPATH=. uv run pytest <aiko-plugins>/official`.

The copy Core ships with is refreshed with
`cd server && uv run python -m companion.pluginhost catalog` (downloads the
signed index and its packages into `server/catalog/`, checked); `catalog
--check` and `tests/test_plugin_store.py` fail when that copy is not signed
or a package does not match it.

## The client part

> Nothing shows a client part since the web client was deleted (2026-12-15).
> A plugin that wants a screen in the app adds a plugin app instead (SDK 1.8).
> The route below still serves the file, for older hubs.

A plugin with `entry.client` gets a piece of the hub. The file is an ES module
served by the bot (for loaded plugins only) and imported by the client; it
exports `activate(host)`:

```js
export function activate(host) {
  host.addPanel({
    id: "status",
    title: "Twitch chat",
    mount(el) {
      el.textContent = "Connected.";
      return () => {};            // optional: called when the panel closes
    },
  });
}
```

Panels show under the hub's "Panels" tab. Plain DOM is enough; bundle anything
else into the one file.

## The part on the app's PC

A plugin with `entry.device` has a `device/` folder: Python that runs on the
PC with the desktop app, not in Core. The app runs a helper there (Settings →
This PC → "Let her use this PC"; the screen agent, `companion.vision.agent`)
that keeps one connection to Core. Over it Core sends each enabled plugin's
`device/` folder as a zip with its SHA-256; the helper checks the hash,
keeps a copy under `~/.aiko/device-plugins/<id>/`, imports the module and
calls `register(ctx)` with an `aiko.device.DeviceContext`:

- `on_message(listener)` and `await send(data)`: talk to the plugin's server
  part (`ctx.device` there);
- `await status(text, progress=None, error=False)`: the PC line on the card;
- `data_dir`: a folder of its own on that PC, for downloads;
- `show_window(executable)`: a window her screen may show while the person
  keeps other windows private;
- `add_picture_source(id, name, read)`: a picture of its own for her (SDK 1.30,
  above);
- `on_disconnect(listener)` and `on_unload(listener)`: Core went away, or the
  plugin was turned off. Stop whatever acts on the PC there.

The PC part may use only the standard library and what the helper ships
with (mss, pillow, numpy, websockets, loguru); heavier things it downloads
itself into `data_dir`, with `status` showing the progress. A part that
fails to load is reported on the card and the helper goes on. Run the
helper by hand with `python -m companion.vision.agent --hub <address>`;
`--no-plugins` keeps it to the screen.

Messages, as JSON over the helper's connection: `plugins` (Core's list of id,
version, sha256, permissions), `plugin-get` and `plugin-code` (the zip), `plugin-loaded`,
`plugin` (data both ways), `plugin-status`
(`companion/pluginhost/devices.py` has the details).

The game body (`docs/GAME_BODY.md`) is the first plugin built this way.

## Safety

A code plugin is ordinary Python running inside the bot, with everything the
bot can reach: the microphone, the screen, memory, voice prints, your files.
Installing one is installing a program. Read it first, or get it from someone
you trust. Declarative plugins carry no code and are safe to share.
