# Runpod: a rented graphics card

Moves Aiko's hearing and voice to a graphics card you rent by the minute, when your own computer is slow.

Source: [`official/runpod`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/runpod). Licence: MIT.

## What it does

[Runpod](https://www.runpod.io) is **another company's paid service** with its own terms. You pay Runpod from your own account; Aiko takes nothing. Without this plugin everything works at home, as before.

1. Create a Runpod account and put money on it. Runpod starts a computer only when there is enough for an hour; 10 dollars is plenty to try.
2. Create a key in Runpod's settings and paste it on the plugin's page.
3. Choose a ready set and press «Turn on» twice; the price is said before the second press. It takes a few minutes: the new computer first downloads its programs and models. Until then she speaks from home.

| Set | Hearing | Voice | Card, about |
|---|---|---|---|
| Quick start (Russian) | GigaAM Multilingual v2 | TeraTTS v2 | RTX A4000, $0.25 an hour |
| Her own live voice (Russian) | GigaAM Multilingual v2 | ESpeech-TTS-1 | RTX A5000, $0.27 an hour |
| Any language | Whisper large-v3 | stays at home | RTX A4000, $0.25 an hour |
| Own set | your choice | your choice | your choice |

Only models that know the language you speak to her in are offered. If that language changes while the card is on and its models do not know the new one, she goes back to the models at home and the card is turned off.

**So it never costs too much:** it turns itself off when nobody talks (30 minutes, or your choice), at the longest time you allow, and when it stops answering. It never rents a dearer card than the one whose price you saw. If Aiko or your computer dies, the rented one ends itself within about 25 minutes.

It is marked experimental: the server was run with every model on an ordinary computer, a whole run on a rented card is still to be seen.

## How it works

```mermaid
sequenceDiagram
    participant You
    participant Plugin
    participant Core as Aiko's Core
    participant Runpod
    participant Box as The rented computer
    You->>Plugin: Turn on
    Plugin->>Core: rent this card (Core holds the key)
    Core->>Runpod: create
    Runpod->>Box: a public image, the open server in its start command
    Box->>Box: packages from PyPI, models from Hugging Face
    Plugin->>Box: are you ready?
    Box-->>Plugin: ready
    Plugin->>Core: hear and speak there from the next phrase
    Core->>Box: what you say, what she answers
    Plugin->>Core: nobody talks: back home, end the computer
    Core->>Runpod: terminate
```

- [`server/runpod_cloud/__init__.py`](server/runpod_cloud/__init__.py): turning on and off, looking after the computer, the page's requests.
- [`server/runpod_cloud/models.py`](server/runpod_cloud/models.py): what the server can run and the ready sets. Names and languages come from Aiko's own catalogue.
- [`server/runpod_cloud/rent.py`](server/runpod_cloud/rent.py): the request to Runpod and the start command.
- [`server/runpod_cloud/pod/server.py`](server/runpod_cloud/pod/server.py): the open speech server. It talks the OpenAI audio API, so other programs can use it too.

There is no image of ours to trust or to keep up to date: it starts from the public image of [uv](https://github.com/astral-sh/uv), with every package at a pinned version.

The models are downloaded from their authors, each under its own terms: [GigaAM](https://huggingface.co/ai-sage/GigaAM-Multilingual-v2) by Sber, MIT; [Whisper](https://huggingface.co/openai/whisper-large-v3) by OpenAI, MIT; [TeraTTSv2](https://huggingface.co/TeraSpace/TeraTTSv2) by TeraSpace, Open RAIL-M, with this credit; [ESpeech-TTS-1](https://huggingface.co/ESpeech/ESpeech-TTS-1_SFT-256K), Apache-2.0 on its page, though it may be built on F5-TTS weights that forbid commercial use, so check that your use fits.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_app` | the page `card` | every request of the page |
| `ctx.add_job` | a look once a minute, which finds a computer rented before a restart | nothing |
| `ctx.on_unload` | what to do when the plugin is turned off or updated: back home | nothing |
| `ctx.data_dir` | nothing | its own folder |
| `ctx.gpu` | your key, once, to keep; the request to rent and to end | whether there is a key, the cards with prices, the balance, Aiko's own limits. Never the key |
| `ctx.speech.claim` | that it may bring hearing and voice | nothing |
| `ctx.speech.on_visitor` | a listener | a call when somebody comes to talk |
| `ctx.speech` | the rented server's address and this run's key | the language spoken, the models at home, the models that know that language, her voice clips, whether anybody talks now |

## What leaves the computer

To Runpod: the key (sent by Core), the card, the open server's text, the names of the packages and a key made for this one run. To the rented computer, over HTTPS: what is said to her and what she answers, which it does not keep; and her voice clips, only when you choose the cloned voice. No memory, no other keys, no code of Aiko's own.

## Permissions

| Permission | Why |
|---|---|
| `gpu`: `runpod` | renting and ending the computer |
| `gpu`: `account` | handing your key to Core to keep, and deleting it |
| `speech`: `serve` | moving her hearing and voice there |
| `network`: `*.proxy.runpod.net` | asking the rented computer whether it is ready and still there |

## Its data

`state.json` in its folder: the chosen set and limits, what was spent by day, and the computer rented now with that run's own key. Removing the plugin deletes it and ends the computer. Your Runpod key is not there: it is in the system's password store, until you press «Remove the key».

## Its own API

No tools: she cannot rent anything by herself. She turns it on when you come only if you switched that on.

**Requests of the page** (`aiko.call({op: ...})`); each answers with everything the page shows

| Request | What it does |
|---|---|
| `state` | only the answer |
| `key` | checks the key with Runpod and has Core keep it; not while a computer is rented |
| `forget` | deletes the key; not while a computer is rented |
| `set` | `name` and `value`: the set, one of its own choices, a limit, or turning on by itself |
| `on` | rents a computer |
| `off` | back home, then ends it |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/runpod -o /tmp/runpod.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/runpod/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/runpod/CASES.md).
