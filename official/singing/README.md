# Singing

She sings in her own voice, and learns new songs from your own files.

Source: [`official/singing`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/singing). Licence: MIT.

## What it does

The plugin installs small. Its second step, offered right after the install, downloads the singing models (about 8 GB) to the disk you choose. Then give her a song file, on the page or in the chat: in the background the voice in it is sung again in hers, note for note, and the song appears in her list. Ask «sing …» or press play.

## How it works

```mermaid
flowchart TD
    You -->|a song file: page or chat| Plugin
    You -->|«sing …»| Aiko
    Aiko -->|sing| Plugin
    Plugin -->|ctx.songs.sing| Player[Core plays it: the app, or her voice in a call]
    Plugin -->|starts, lowest priority| Studio[studio.py: a program of its own]
    Voice[Core: a calm sample of her voice] --> Studio
    Studio -->|1 split the voice from the music| Studio
    Studio -->|2 sing it again in her voice| Studio
    Studio -->|3 mix| Library[(Her song library in Core)]
    HF[huggingface.co, pypi.org …] -->|once, checked by SHA-256| Studio
```

- [`lessons.py`](server/singing/lessons.py): the list of songs and the work on them, one at a time; a song cut off by a restart goes on.
- [`studio_setup.py`](server/singing/studio_setup.py): makes the studio, a Python environment of its own with the models; each model file is pinned by its SHA-256.
- [`studio.py`](server/singing/studio.py): the three steps above. It runs as a separate program, which is given none of Core's keys.
- [`sound.py`](server/singing/sound.py): reads the file you give (20 seconds to 8 minutes).

The models: SoulX-Singer (Apache-2.0), MelBand RoFormer (MIT), RMVPE, Whisper base (Apache-2.0).

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_tool` | `sing`, `learn_song` | her calls with their arguments |
| `ctx.songs.sing` | the song's name, or nothing | which song starts, or the songs there are; Core plays it |
| `ctx.songs.stop` | nothing | whether a song was stopped |
| `ctx.songs.voice` | nothing | the active character's voice: its id, language and a calm sample |
| `ctx.songs.knows` | title, artist, voice | whether she knows it already |
| `ctx.songs.add` | the finished recording, title, artist, voice | its place in her library |
| `ctx.songs.learning` | the songs on their way, with percent | nothing; the app's list shows them |
| `ctx.received` | the name of a file you sent | its path; the plugin deletes the file once it is taken |
| `ctx.add_app` | the pages `songs` (on the Songs screen) and `models` (the second step) | every request of the pages |
| `ctx.open_app` | which page, and which button to light up | whether it opened in the app you talk from |
| `ctx.add_job` | `learn`, and `again` every ten minutes | a call to work on the next song |
| `ctx.start_job` | `learn` | Core runs it in the background, also after a restart |
| `ctx.tell_owner` | «I have learned …» | whether it reached you |
| `ctx.set_next_step` | the page `models` while the models are missing | nothing; the plugin's card shows the button |
| `ctx.set_status` | the download's line and percent | nothing; the plugin's card shows it |
| `ctx.disks` | nothing | the disks of Core's computer and their free room |
| `ctx.place_cache` | the disk you chose | the folder there |
| `ctx.cache_dir` | `studio` | where the models are |
| `ctx.data_dir` | nothing | the plugin's folder |
| `gendered` | a line with `{she|he}` | the words that fit the active character |
| `ctx.on_unload` | what to do when it is turned off: stop the work | a call at that moment |

## What leaves the computer

**Your songs and her voice stay on your computer.** The network is used once, when you press Download: the models from huggingface.co, SoulX-Singer's source from GitHub, and Python with its packages. Nothing is uploaded, and she never looks for songs on the internet.

## Permissions

| Permission | Why |
|---|---|
| `songs`: `sing` | to play a song, add a finished one and use her voice's sample |
| `network`: `huggingface.co` | the models |
| `network`: `codeload.github.com`, `github.com` | SoulX-Singer's source at one pinned commit, and Python itself |
| `network`: `pypi.org`, `files.pythonhosted.org`, `download.pytorch.org` | the Python packages of the studio |

## Its data

In `~/.aiko/plugin-data/singing/`: `songs.json`, `settings.json`, `setup.json`, `pace.json` (how fast this computer works) and `work`, the songs in progress. `studio`, the models, is there too or on the disk you chose. `studio` and `work` are in no backup. Removing the plugin deletes all of it. Learned songs are in Core's song library.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `sing` | `song` (optional), `stop` | `singing`, or the `songs` there are |
| `learn_song` | `title`, `artist`, `file`, `open_now` | the song is in the queue, how it goes, or the page was opened |

**Requests of the pages** (`aiko.call({op: ...})`; files go with `aiko.send`); each answers with the whole view

| Request | What it does |
|---|---|
| `look` | `file`, `name`: title, artist and length of a sent file |
| `learn` | `file`, `title`, `artist`: into the queue |
| `cancel`, `again` | `id`: take a song off, or try a failed one again |
| `install` | `disk`: download the models |
| `stop_install` | stop the download; it goes on from there later |
| `remove` | delete the models |
| `set` | `name`, `value`: processor or graphics card, now or at night, whether she tells you |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/singing -o /tmp/singing.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/singing/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/singing/CASES.md).
