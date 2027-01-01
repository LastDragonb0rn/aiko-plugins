---
name: aiko-plugin-permissions
description: Choose an Aiko plugin's permissions and make it run in Aiko's plugin sandbox. Use when editing [permissions] in plugin.toml, when a plugin goes online, reads files or the screen, or when it fails with "a sandboxed plugin cannot bring" or a PermissionError.
---

# Permissions and the sandbox

## Where the files are

Paths here are in the public repository `LastDragonb0rn/aiko-plugins`. Work
from a fresh checkout beside the plugin, never from memory (the SDK grows
every week), and read a file there before you rely on it:

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins   # or: git -C aiko-plugins pull
```
Until a maintainer has reviewed a version, people's Aiko runs it in a sandbox:
a process of its own with no Core, no keys, no other files and only the hosts
you declared. So write for the sandbox from the start. What it allows is in
`sdk/PLUGINS.md`, "Who runs in the sandbox" and "Sandbox"; what the store looks
at is in `POLICY.md` and `aiko_registry/scan.py`.

## Choose the fewest

1. Start with no `[permissions]` table at all. Tools, tiles, pages, jobs,
   settings and `ctx.data_dir` need none.
2. Add one only when a call asks for it; `sdk/PLUGINS.md` names the permission
   beside each call. Most used:

   | You call | In `plugin.toml` |
   |---|---|
   | any internet host | `network = ["api.example.com"]` |
   | `ctx.think` | `brain = ["think"]` |
   | `ctx.choose_move`, `TableGame` | `brain = ["play"]` |
   | `ctx.record_game`, `ctx.game_score` | `memory = ["games"]` |

3. Write the host you talk to, not a wider one. `*.example.com` only when the
   name really varies.
4. Say why in a comment beside each, and in the README's "Permissions" and
   "What leaves the computer". A reviewer reads those two first.

## Keep it inside the sandbox

- Write only in `ctx.data_dir`. Read nothing else of the person's: when the
  plugin needs a file, let them give it through the page (`aiko.send`).
- Start no programs, load no native library, no `eval`, `exec` or `pickle`.
- `localhost` is out of reach on Windows.
- Ask the character's gender and the like through `aiko.sdk`, never by looking
  into Aiko's folder.
- Some calls never work there (pipeline stages, voices, the screen, the PC
  part, the GPU). If the idea needs one, tell the person before you build it:
  the plugin will not start for anybody until it has been reviewed.

`official/wikipedia` is the example: one host, one permission, one reason.

## Done when

```bash
uv run --project aiko-plugins aiko-registry check my-plugin
```

prints no error, and you can explain every `note:` it prints.
