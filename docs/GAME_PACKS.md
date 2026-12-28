# Teach Aiko your game

Aiko watches any game and gives a short hint when it helps. A **game pack**
tells her what matters in one certain game: what is where on the screen, what
to remind you of, what to keep quiet about, and which mistakes come back. It is
a plugin with no code: one text file you can write in a text editor.
[`official/apex-pack`](../official/apex-pack) is a complete one to copy.

## 1. Two files

```
my-game-pack/
├── plugin.toml   what the pack is and which game it is for
└── game.md       what she should know
```

`plugin.toml`:

```toml
[plugin]
id = "my-game-pack"              # lowercase letters, digits, dashes
name = "Knows My Game"
version = "1.0.0"
author = "you"
description = "What matters in My Game, for {her|his} hints while you play."
aiko_api = ">=1.31,<2.0"
kind = "declarative"             # no code

[game]
names = ["My Game"]              # as Steam or the game's window writes it
```

"My Game" also covers a longer name that starts the same way ("My Game:
Gold Edition"), but not a sequel: list "My Game 2" as well if the pack fits it.

## 2. game.md

Up to four parts, each under its own heading, in English (she speaks your
language anyway). Leave out what you do not need; other headings are refused.
All of it together: at most 6,000 characters. She reads the first three at
every look, so every line costs time.

| Part | What goes there | Example |
|---|---|---|
| `# Screen` | Where things are and how to read them, above all what is easy to misread | "Bottom left: health is the red line. The blue one is experience, not mana." |
| `# Remind` | What is worth a word, and when | "Quiet and no potions left: buy some before the boss." |
| `# Quiet` | What she should never mention | "The map and the inventory. The score." |
| `# Tactics` | Mistakes that come back in a match, and what to do instead | "Dies alone in the jungle twice: go with the team." |

`# Tactics` is used only with the plugin **Watches you play**: with it she
follows the whole match and advises in the calm, when a mistake has shown at
least twice.

Text between `<!--` and `-->` is for people and is not read.

What works:

- **Say what is on the screen**, not what you know. "A red card means knocked"
  helps; "teammates are important" does not.
- **Say what looks like a problem and is none**: a short bar that is full, a
  number that is missing on purpose. A false hint is worse than none.
- **Say when**: "after a fight", "when it is quiet". In a fight she keeps quiet.
- **No numbers that a patch will change.**
- Your own habits ("I play support", "do not mention loot") do not belong in a
  pack: just tell her, she keeps them in her notebook for that game.

## 3. Try it

1. Copy the folder to `~/.aiko/plugins/my-game-pack/` on the PC where Aiko's
   Core runs, restart Core, turn it on in Settings → Plugins. A mistake in the
   files is written on its card.
2. Start the game and have her watch. Core's log says
   `My Game has a game pack (my-game-pack)`.
3. Play, and note where she kept quiet though she should not have, and where
   she said too much. Change `game.md`, restart Core, play again. Change one
   thing at a time.

## 4. Share it

Put the folder into a public GitHub repository with a licence and list it in
the store the way every plugin is listed: steps 5 and 6 of
[WRITING.md](WRITING.md). Write your own words, not a copy of a wiki or a guide,
and say in the description that the pack is not made by the game's publisher.
