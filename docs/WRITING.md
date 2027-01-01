# Write a plugin

A plugin adds something to Aiko without touching her code: a tool she can
call, a game, a tile on her home screen, a page in her app, a background job,
a voice or a pair of ears. This guide takes you from nothing to a plugin in
the store in six steps. Every part of the API is in the reference,
[`sdk/PLUGINS.md`](../sdk/PLUGINS.md); worked examples are in
[`official/`](../official).

Working with a coding agent (Claude Code, Codex, ...)? Give it the skills from
[Write a plugin with a coding agent](CODING_AGENTS.md) and it follows this guide.

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/) (or plain pip).
You do not need Aiko's own source.

## 1. Start from the template

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cp -r aiko-plugins/template my-plugin
cd my-plugin && git init
```

[`template/`](../template) is a complete plugin that passes its tests and the
store's checks as it is:

```
my-plugin/
├── plugin.toml                  what the plugin is: id, version, SDK versions, permissions
├── server/my_plugin/__init__.py its code: register(ctx) adds what the plugin brings
├── tests/test_my_plugin.py      tests against the public SDK only
├── pyproject.toml               for development only (aiko-sdk, pytest)
├── README.md, LICENSE           go into the package with the code
└── .github/workflows/release.yml  builds the package when you push a tag
```

## 2. Name it

Pick an id: lowercase letters, digits and dashes, not taken in the store
(`plugins/` here) and not in [`policy/reserved-ids.json`](../policy/reserved-ids.json). Then
rename it everywhere:

- `plugin.toml`: `id`, `name`, `author`, `description`, and `entry.server`
  (`<module>:register`);
- the folder `server/my_plugin/` to your module name (the id with
  underscores);
- the test: its file name, the import and every `plugin_id="my-plugin"`;
- `name` in `pyproject.toml`, and there the same lowest SDK version as in
  `aiko_api`;
- `README.md`, the comment at the top of `plugin.toml`, and the year and your
  name in `LICENSE`.

`aiko-registry check` (step 4) finds what was left behind.

Pick a licence from [`policy/licenses.json`](../policy/licenses.json); the
template's is MIT.

## 3. Write it

The SDK is one package:

```bash
uv sync          # or: pip install aiko-sdk pytest
```

`register(ctx)` is called once when Aiko loads the plugin; everything the
plugin brings goes through `ctx` (`aiko.sdk.PluginContext`). The template
adds one tool:

```python
async def number_fact(params: FunctionCallParams, number: int):
    """Tell a short fact about a whole number.

    Args:
        number: The number to tell about, e.g. 7.
    """
    await params.result_callback({"fact": fact_about(number)})

ctx.add_tool(number_fact)
```

The function's name, typed parameters and docstring are what her model sees,
so write them for the model: say when to call it and what each argument is.
She reads the result and says it in her own words.

What else a plugin can add, and where it is in the reference:

| You want | `ctx` | Reference section |
|---|---|---|
| Settings the user changes in the app | `class Config(PluginConfig)`, `live(...)` | The code, Settings and profiles |
| Tell her something happened | `Sensor`, `ctx.publish(...)` | The code |
| A tile on her home screen | `ctx.add_widget(...)` | The code |
| A step or a trigger for her commands | `ctx.add_command_step`, `ctx.add_trigger` | The code |
| A voice party game | `ctx.add_game(...)`, `speaker(params)` | The code |
| A page in her app | `ctx.add_app(...)` | The code |
| Work on a clock or in the background | `ctx.add_job`, `ctx.start_job` | The code |
| Ask her brain to think about text | `ctx.think(...)` (permission `brain = ["think"]`) | The code |
| Files that stay between runs | `ctx.data_dir` | The code |
| A part on the PC with the app | `[entry] device`, `aiko.device` | The part on the app's PC |
| What she should know about one game | no code at all: `game.md` | [Teach Aiko your game](GAME_PACKS.md) |

Rules the store checks (it scans the code and refuses or flags it):

- Import from `aiko.sdk` (and `pipecat`, `pydantic`) only, never `companion`:
  that is Aiko's inside and changes without notice.
- No starting programs, no `eval`/`exec`/dynamic imports, no native code, no
  obfuscation.
- Every internet host the code talks to is listed in `[permissions] network`.
- Python packages Aiko does not ship go in `[dependencies] python`, each
  pinned `name==version`, the whole set. Big files (models, voices) are
  downloaded at run time with a pinned hash, never put in the package
  (limit 64 MiB).
- Text that goes out as her own words unchanged (`ctx.tell_owner`) is in her
  language (Russian). What a tool returns and what its docstring says may be
  English: she puts it into her own words. The plugin's names and descriptions in the store are in English, Ukrainian
  and Russian (step 6).

### Say how it works

`README.md` goes into the package and is what the store's card links to. Keep
the parts of the template's: what it does, a diagram ([Mermaid](https://mermaid.js.org),
GitHub draws it), **what it takes from Core and what it gives** (every `ctx`
call), what leaves the computer, each permission and why, its data, its tools.
[`official/`](../official) has twenty examples; a test there compares each one with
the code (`tests/test_readmes.py`), so none is released without it.

## 4. Test it

```bash
uv run pytest
```

Keep the logic in plain functions a test can call, and test `register` with a
real `PluginContext`, as the template does: no running Aiko is needed.

Then run the store's own checks on the folder, from the one that holds both
your plugin and the clone of this repository:

```bash
uv run --project aiko-plugins aiko-registry check my-plugin
```

An `error:` is what the store refuses; a `note:` is what it will show, or what
works only after a maintainer's review.

## 5. Try it in your Aiko

Copy the folder (or a link to it) into `~/.aiko/plugins/<id>/` on the PC
where Aiko's Core runs, restart Core, then turn the plugin on in the app:
Settings → Plugins, the list of installed plugins (not the store cards).
Core's log says `Plugins: <id> (loaded)`, or what is wrong with the
manifest, all at once. Ask her to use it.

## 6. Release it and put it in the store

Push the plugin to a public GitHub repository. Bump `version` in
`plugin.toml`, then push the tag `v<version>`: the template's
`release.yml` builds the `.aiko` package, attests where it was built from and
attaches it to a GitHub release. Then open a pull request here with the
listing (`aiko-registry ingest OWNER/REPO v<version>`); the
[README](../README.md#listing-a-plugin) has the details, and
[POLICY.md](../POLICY.md) what a reviewer looks for.
