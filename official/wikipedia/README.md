# Wikipedia

She looks a subject up on Wikipedia and answers from the article.

Source: [`official/wikipedia`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/wikipedia). Licence: MIT.

## What it does

Ask about a person, a place or a thing. She finds the best matching article in Russian, Ukrainian or English and reads its opening (at most 1500 characters). The language used when you name none is a setting, `language`.

## How it works

```mermaid
sequenceDiagram
    participant You
    participant Aiko as Aiko (Core and her brain)
    participant Plugin
    participant Wikipedia
    You->>Aiko: «Who was Ada Lovelace?»
    Aiko->>Plugin: wikipedia(query, language)
    Plugin->>Wikipedia: search, then the article's summary
    Wikipedia-->>Plugin: title, opening, address
    Plugin-->>Aiko: title, text, url, language
    Aiko-->>You: says it in her own words
```

One file: [`server/wikipedia/__init__.py`](server/wikipedia/__init__.py). Two requests per question, 15 seconds at most; when Wikipedia does not answer she is told so.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_tool` | the function `wikipedia` | the call with its arguments when she decides to look something up |
| `ctx.config` | the shape of its settings (`Config`) | `language`: `ru`, `uk` or `en`, as set in the app |

## What leaves the computer

The words she searches for, to `ru.`, `uk.` or `en.wikipedia.org`, with the program name `Aiko-wikipedia-plugin`. No account, no name of yours, no key. What a tool returns, like everything said in a talk, is read by her brain: when you chose a cloud model for it, that text goes to that provider, and to nobody else.

## Permissions

| Permission | Why |
|---|---|
| `network`: `*.wikipedia.org` | to read the articles; nothing else is reachable by this plugin |

## Its data

None: articles are not kept.

## Its own API

**Tools she can call**

| Tool | Arguments | Answer |
|---|---|---|
| `wikipedia` | `query`, `language` (optional) | `title`, `text`, `url`, `language`, or `error` |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/wikipedia -o /tmp/wikipedia.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/wikipedia/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/wikipedia/CASES.md).
