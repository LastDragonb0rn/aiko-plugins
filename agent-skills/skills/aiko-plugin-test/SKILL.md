---
name: aiko-plugin-test
description: Test an Aiko plugin against the public aiko-sdk without Aiko, then try it in a running Aiko. Use when writing tests for an Aiko plugin, checking that it works, or finding out why Aiko does not load it.
---

# Test an Aiko plugin

## Where the files are

Paths here are in the public repository `LastDragonb0rn/aiko-plugins`. Read them
in a checkout beside the plugin, never from memory: the SDK grows every week.
None there yet?

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
```
## Without Aiko

The SDK is on PyPI as `aiko-sdk` and is all the tests need: `uv run pytest` in
the plugin's folder. `template/tests/test_my_plugin.py` shows the whole way:
plain logic called directly, then `register` with a real `PluginContext` and a
tool called through `result_callback`.

- **A tile**: `await ctx.widgets["id"].read()`.
- **A page**: `await ctx.apps["id"].call({...})`; look at the page itself in a
  browser with a small stand-in for `window.aiko`.
- **A job**: `await ctx.jobs["name"].run({})`.
- **Files**: set `AIKO_HOME` to pytest's `tmp_path` before `ctx.data_dir` is
  read, as `official/books/tests` does. Never let a test touch the real
  `~/.aiko`.
- **The network**: put a stand-in for the function that goes online. A test
  that needs the internet fails for somebody else.

- **The oldest SDK you promise** in `aiko_api`:
  `uv run --with "aiko-sdk==1.N" pytest`. A plain run takes the newest.

A test that only checks that `register` added something proves little: call it
and look at the answer, and at the empty and the broken case too.

Then the store's own check, from the folder that holds both:

```bash
uv run --project aiko-plugins aiko-registry check my-plugin
```

## In a running Aiko

Only with the person, on the PC where Aiko's Core runs. Step 5 of
`docs/WRITING.md` has the way: the folder goes to `~/.aiko/plugins/<id>/`, Core
is restarted, the plugin is turned on in Settings → Plugins. Ask before you
restart Core: it cuts off a talk.

- `~/.aiko` also holds the person's memory, keys and settings. Touch your
  plugin's folder there and nothing else.
- A folder put there by hand runs inside Core. People who install the plugin
  get the sandbox first, so try that too: `sandbox: true` beside
  `enabled: true` under the plugin's id in the active profile ("Settings and
  profiles" in `sdk/PLUGINS.md`).
- Core's log says `Plugins: <id> (loaded)`, or why not, with every mistake of
  the manifest at once.
- Then use it as a person would: ask her in plain words, without the tool's
  name. If she does not call it, the docstring is what to change.

`official/dice/CASES.md` is an example of cases to go through by hand.

## Done when

The tests and the check pass, and you have said plainly what was tried in a
running Aiko and what was not.
