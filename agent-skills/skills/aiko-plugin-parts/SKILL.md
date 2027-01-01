---
name: aiko-plugin-parts
description: Add a tool Aiko can call, a tile on her home screen, a page in her app, or a background or scheduled job to an Aiko plugin. Use when writing or changing what an Aiko plugin does.
---

# Add a tool, a tile, a page or a job

## Where the files are

Paths here are in the public repository `LastDragonb0rn/aiko-plugins`. Work
from a fresh checkout beside the plugin, never from memory (the SDK grows
every week), and read a file there before you rely on it:

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins   # or: git -C aiko-plugins pull
```
Everything goes through `ctx` in `register(ctx)`. The reference is
`sdk/PLUGINS.md`; the exact arguments are the docstrings in
`sdk/src/aiko/sdk/context.py`. Search there for the call before you write it.

| Part | Call | Example to read first |
|---|---|---|
| Tool: she does something when asked | `ctx.add_tool` | `official/wikipedia` (goes online, with a setting) |
| Tile: a glance on the home screen | `ctx.add_widget` | `official/cat` (keeps its state in a file) |
| Page: a screen of its own in the app | `ctx.add_app` | `official/books` (one HTML file, no build step) |
| Job: on a clock or in the background | `ctx.add_job`, `ctx.start_job` | `official/books` (`catch_up`) |

A game by voice is tools plus `ctx.add_game`: read `official/quiz`. A board or
card game with a page is the skill `aiko-plugin-table-game`.

## What goes wrong most often

**Tool**
- Her model decides from the name, the typed arguments and the docstring
  alone. Say when to call it, when not to, and give an example value.
- Return facts as a small dict through `params.result_callback`; she puts them
  into words. On failure return `{"error": "..."}`, never raise.
- Never block: `await` the network, `asyncio.to_thread` for slow work.
- Let the code decide whatever a model is bad at: chance, sums, scores, dates.

**Tile**
- `read` is asked about once a minute: return what is already known, and do the
  slow part in a job. Handle the empty state ("nothing yet").
- Give the title and the words in the app's languages (`words`).

**Page**
- One self-contained HTML string: no outside script, font or image, no `fetch`.
  The only way out is `await aiko.call({...})`, which reaches your `call`.
- Colours are the theme's variables (`var(--ground)`, `var(--text)` ...), so
  that it fits a light and a dark theme, and a phone.
- Text from people or the internet goes in with `textContent`, not `innerHTML`.

**Job**
- At most once in 60 s. `heavy=True` for anything that loads the processor.
- Return one short line on how it went; let an error raise, so it shows.

**All of them**
- Files go in `ctx.data_dir` and nowhere else. In tests it follows
  `AIKO_HOME`; never let them write to the real `~/.aiko`.
- What the person changes is a field of `Config`, with `live(...)` when it can
  apply at once.
- The character may be female or male: in Russian and Ukrainian lines about
  her use the `{female|male}` form ("The character's gender" in
  `sdk/PLUGINS.md`).

## Done when

Each part has a test that calls it the way Aiko does (skill
`aiko-plugin-test`), and the README's tables name every `ctx` call and tool.
