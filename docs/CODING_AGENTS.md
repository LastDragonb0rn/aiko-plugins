# Write a plugin with a coding agent

Seven small skills teach a coding agent to write an Aiko plugin. They live in
[`agent-skills/`](../agent-skills) and say what to do in which order, what goes
wrong most often, and which file here to read for the rest. They repeat none
of the documentation, so there is one place to keep current.

| Skill | For | Its example |
|---|---|---|
| [`aiko-plugin-start`](../agent-skills/skills/aiko-plugin-start/SKILL.md) | a new plugin from the template | [dice](../official/dice) |
| [`aiko-plugin-parts`](../agent-skills/skills/aiko-plugin-parts/SKILL.md) | a tool, a tile, a page, a background job | [wikipedia](../official/wikipedia), [cat](../official/cat), [books](../official/books) |
| [`aiko-plugin-table-game`](../agent-skills/skills/aiko-plugin-table-game/SKILL.md) | a board or card game she plays herself | [tic-tac-toe](../examples/tic-tac-toe), then [reversi](../official/reversi) |
| [`aiko-plugin-character`](../agent-skills/skills/aiko-plugin-character/SKILL.md) | a new character to talk to: personality, voice, colour | [dark-lord](../official/dark-lord) |
| [`aiko-plugin-permissions`](../agent-skills/skills/aiko-plugin-permissions/SKILL.md) | the fewest permissions, and the sandbox | [wikipedia](../official/wikipedia) |
| [`aiko-plugin-test`](../agent-skills/skills/aiko-plugin-test/SKILL.md) | tests without Aiko, then a running one | [dice](../official/dice) |
| [`aiko-plugin-publish`](../agent-skills/skills/aiko-plugin-publish/SKILL.md) | the release and the store | [wikipedia](../plugins/wikipedia/plugin.json) |

Then ask in plain words: "make me a plugin for Aiko that reminds me to drink
water, with a tile". The agent needs `git` and [uv](https://docs.astral.sh/uv/),
not Aiko itself.

[`examples/tic-tac-toe`](../examples/tic-tac-toe) was made this way: an agent
with these skills, this repository and nothing else.

## Claude Code

```
/plugin install aiko-plugin-writer --marketplace LastDragonb0rn/aiko-plugins
```

On a version older than 2.1.275, in two steps:

```
/plugin marketplace add LastDragonb0rn/aiko-plugins
/plugin install aiko-plugin-writer@aiko-plugins
```

The newest skills later: `claude plugin update aiko-plugin-writer@aiko-plugins`.

## Codex

Codex reads the same marketplace file and the same skills:

```bash
codex plugin marketplace add LastDragonb0rn/aiko-plugins
codex plugin add aiko-plugin-writer@aiko-plugins
```

The newest skills later: `codex plugin marketplace upgrade`.

## Other agents

A skill is a folder with a `SKILL.md`, the open [Agent Skills](https://agentskills.io)
format. The [`skills`](https://github.com/vercel-labs/skills) tool puts them where
Cursor, Gemini CLI, OpenCode and many others look:

```bash
npx skills add LastDragonb0rn/aiko-plugins
```

By hand: copy the folders from `agent-skills/skills/` into `.agents/skills/` of
your project. An agent that knows no skills can be told "read
`agent-skills/skills/aiko-plugin-start/SKILL.md` and follow it".

## Keeping them true

[`tests/test_agent_skills.py`](../tests/test_agent_skills.py) fails when a skill
names a file, a heading, an SDK call or a command that is gone. So a change to
the SDK or the docs shows which skill to mend.
