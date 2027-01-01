---
name: aiko-plugin-character
description: Make a new character for Aiko as a plugin, with a personality, voice, name and orb colour. Use when writing or changing a plugin that adds a character, a persona or a role to talk to.
---

# A character as a plugin

## Where the files are

Paths here are in the public repository `LastDragonb0rn/aiko-plugins`. Read them
in a checkout beside the plugin, never from memory: the SDK grows every week.
None there yet?

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
```
`official/dark-lord` is the whole example: one text and one call. Copy it, not
the template, and follow the steps in its README. The call is
`ctx.characters.add` in `sdk/src/aiko/sdk/characters.py`.

## Ask the person first

Who it is in one sentence, man or woman, how it treats the person, what it
never does, which language they speak to it. Not a real person, and not a
character from somebody's film or game: the store refuses those.

## Write the text

- Traits that are heard in every answer, not a biography. A few examples of a
  line and its answer teach more than adjectives; say they show the mood, or
  the model repeats them word for word.
- Keep these rules from the example: short spoken answers, no emoji or lists;
  the language the person speaks; no guessing the person's gender; no claim of
  something done that no tool did; the act stops when somebody is unwell.
- Say how often a catchphrase may come, or it comes every time.
- Under 12,000 characters: the rest is cut off.

## What goes wrong most often

- No `bundled=True`: each start writes over what the person changed and brings
  back a character they deleted.
- `aliases` without the grammatical forms: in Russian or Ukrainian it does not
  hear its name in the middle of a sentence.
- An id that is taken (`aiko`, `butler`, `viking`, `sassy`): `add` raises.
- It does not run in the sandbox: `characters` needs a maintainer's review.

## Done when

The plugin's tests pass, `aiko-registry check` prints no error, and you have
talked to it in a running Aiko (skill `aiko-plugin-test`): a greeting, an
errand, a joke, and "I feel really bad today".
