# Books

She reads your books aloud in her own voice.

Source: [`official/books`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/books). Licence: MIT.

## What it does

Put EPUB, FB2 or TXT files into a folder and ask «read me …». She stops when anyone talks and goes on from there. Each listener has a bookmark of their own. Asked what happened so far, she tells only what that listener has heard: no spoilers.

## How it works

```mermaid
flowchart LR
    Folder[(Your books)] --> Plugin
    You -->|«read me …»| Aiko
    Aiko -->|books_read| Plugin
    Plugin -->|text + bookmark| Reader[Core reads aloud, keeps the place]
    Job[Every half hour, while nobody talks] --> Plugin
    Plugin -->|only the part you heard| Brain[Her brain]
    Brain -->|summary| Plugin
    Plugin -->|the story so far| Aiko
    Page[Library page] <-->|titles, progress| Plugin
```

[`library.py`](server/books/library.py) turns the files into plain text with chapters, with Python's standard library only. The text of the book itself never enters her conversation: Core speaks it piece by piece.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_tool` | the three functions below | her calls with their arguments |
| `speaker` | the tool call she made | who said it: a key, a name and whether it is sure (`Speaker`) |
| `read_aloud` | the text, a key for the bookmark, where to start, title and chapter | Core reads it in her voice and keeps the place |
| `place` | the bookmark's key | how far this listener has heard |
| `ctx.think` | the summary so far and the next part heard, at most 20,000 characters | the updated summary |
| `ctx.add_job` | `catch_up`, a heavy job every half hour | a call when nobody is talking |
| `ctx.add_app` | the page `library` | its request for the list |
| `gendered` | a line with `{her|him}` | the words that fit the active character |
| `ctx.config` | the shape of its settings | `folder`, when you chose one of your own |
| `ctx.data_dir` | nothing | the plugin's folder |

## What leaves the computer

The plugin opens no connection of its own. For the summaries, and when you ask what happened, the part of the book you have **already heard** goes to her brain; when you chose a cloud model for it, that goes to that provider.

## Permissions

| Permission | Why |
|---|---|
| `brain`: `think` | to sum up in the background what each listener has heard: at most three requests every half hour |

## Its data

In `~/.aiko/plugin-data/books/`: `library`, the folder for your books (unless you chose another); `cache`, the books as plain text; `listening.json` and `summaries.json`. When you remove the plugin you may keep `library`; `cache` is in no backup, it is made again. Bookmarks are Core's own, in `~/.aiko/reading.json`. A folder you chose yourself is only read.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `books_list` | none | the books with chapter and percent |
| `books_read` | `title`, empty for the last one | reading starts, or the titles there are |
| `books_story_so_far` | `title`, empty for the last one | chapters heard, the summary, the last pages heard |

**The page** makes one request, `aiko.call({})`: the books, your progress in each, the folder.

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/books -o /tmp/books.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/books/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/books/CASES.md).
