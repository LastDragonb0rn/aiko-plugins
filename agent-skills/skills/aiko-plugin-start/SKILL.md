---
name: aiko-plugin-start
description: Start a new plugin for Aiko (the voice AI companion) from the official template. Use when someone asks to make, write or begin an Aiko plugin, add-on or extension, before any of its code is written.
---

# Start an Aiko plugin

## Where the files are

Paths here are in the public repository `LastDragonb0rn/aiko-plugins`. Work
from a fresh checkout beside the plugin, never from memory (the SDK grows
every week), and read a file there before you rely on it:

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins   # or: git -C aiko-plugins pull
```
The guide is `docs/WRITING.md`: read it whole, it is short. You do not need
Aiko's own source, and it is not public.

## Steps

1. **Decide what it adds**, with the person, in one sentence: what they say or
   press, and what Aiko does then. The table in `docs/WRITING.md` ("What else
   a plugin can add") says which `ctx` call that is. A plugin that only tells
   her about one video game needs no code: follow `docs/GAME_PACKS.md` instead.
2. **Pick an id**: lowercase letters, digits and dashes; not a folder in
   `plugins/`, not in `policy/reserved-ids.json`.
3. **Copy `template/`** to a folder of its own outside the checkout and
   rename it everywhere, as step 2 of the guide lists. Fill in `LICENSE`.
4. **Set `aiko_api`** in `plugin.toml` to the first SDK version that has every
   call you use: `sdk/PLUGINS.md` marks each one "(SDK 1.N)". The newest is
   `version` in `sdk/pyproject.toml`; a lower minimum reaches more people.
   Put the same minimum in `pyproject.toml` (`aiko-sdk>=1.N`).
5. **Run the template's tests before you change its code**, so that a later
   failure is yours: `uv run pytest` in the plugin's folder.
6. **Write the code**, with the skill for the part: `aiko-plugin-parts` (tool,
   tile, page, background job) or `aiko-plugin-table-game`. Then
   `aiko-plugin-permissions`, `aiko-plugin-test`, `aiko-plugin-publish`.

## Example

`official/dice` is the smallest complete plugin in the store: three tools, a
tile, a command step and a trigger in one file, with its README and tests.

## Done when

The tests pass, and the store's check finds no template leftovers (from the
folder that holds both):

```bash
uv run --project aiko-plugins aiko-registry check my-plugin
```
