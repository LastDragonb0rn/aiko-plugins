# Dark lord

Malikith, a would-be dark lord, as a character you can switch to. And the example to copy when you want to make a character of your own.

Source: [`official/dark-lord`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/dark-lord). Licence: MIT.

## What it does

Adds one character. Malikith is pompous and theatrical: buying milk, a timer, a lost match, everything is part of his grand evil plan. He only talks like a villain: he does the errand properly, and drops the act when somebody is unwell. Choose him in Settings → Who she is. He knows the people and conversations Aiko knows, and has a mood of his own. He speaks the language you speak to him.

## Make your own character

1. Copy this folder and give it another `id` and `name` in `plugin.toml`.
2. Write who the character is in [`server/dark_lord/character.txt`](server/dark_lord/character.txt): who it is in one sentence, five traits, five short examples of a line and its answer, where the act stops, how it speaks. The text is spoken aloud, so it has to forbid emoji and lists.
3. Change the lines in [`server/dark_lord/__init__.py`](server/dark_lord/__init__.py): its id, name, the forms of the name people say, gender, first words, voice and the colour of its orb.
4. Run the tests and `aiko-registry check`, then install the folder in a Core of your own and talk to it.

| Field | What to put |
|---|---|
| `voice` | `ru_f1`, `ru_f2`, `ru_f3` (female), `ru_m1`, `ru_m2`, `ru_m5`, `eng_m4` (male): voices that come with Aiko |
| `orb` | a colour, `#rrggbb` |
| `aliases` | each spelling and grammatical form of the name; Core listens for them |
| `{form for her\|form for him}` in the text | both grammatical forms, in case the person changes the character's gender |
| `{swearing}` in the text | where Core puts its rule about strong language, as the person set it |

A character has no body: it is a voice and a coloured orb until the person adds an avatar. Do not use a real person's name or a character somebody else owns.

## How it works

```mermaid
flowchart LR
    Text[character.txt] --> Plugin
    Plugin -->|at every start: name, text, voice, colour, bundled| Core[Core: characters]
    Core -->|first time, or your text changed| Persona[His persona and profile]
    Core -->|the person changed or deleted him| Nothing[Left as it is]
    Persona --> Switch[You switch to him in the app]
```

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.characters.add` | id, name, who he is, first words, names he answers to, gender, voice, colour, `bundled` | the character, or nothing when you deleted him |

## What leaves the computer

Nothing. The plugin opens no connection. Once you talk to Malikith, his text is part of what the brain reads.

## Permissions

| Permission | Why |
|---|---|
| `characters`: `add` | to add Malikith; it cannot touch your characters or the ones that come with Aiko |

A plugin with this permission runs only after a maintainer has reviewed it, not in the sandbox: a character is a text the brain obeys.

## Its data

None of its own. Malikith is written beside your other characters in `~/.aiko/persona/`. When you remove the plugin you choose whether he stays.

## Its own API

No tools.

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/dark-lord -o /tmp/dark-lord.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/dark-lord/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/dark-lord/CASES.md).
