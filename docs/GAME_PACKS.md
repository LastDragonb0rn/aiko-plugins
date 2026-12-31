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

Some games draw a line on the small map from the player to the next safe area, only
while the player is outside it. A model mostly does not see a thing that thin, so
Aiko can look for it by its pixels (`aiko_api = ">=1.37,<2.0"`):

```toml
[game.next_area]
map = [0.026, 0.046, 0.152, 0.269]  # the frame of the map: left, top, right, bottom
player = [0.0885, 0.1574]           # where the line starts
line = "orange"                     # the only colour so far
frame = "white"                     # the map's frame; without it on the screen nothing is looked for
north = "top"                       # only if the map does not turn with the player (Aiko 1.38)
```

All in parts of a full 16:9 screenshot: 0 is left or top, 1 is right or bottom. With
`north` she says on which side of the compass the next area lies. Leave the table out
when your game has no such line.

Three numbers can be read by their pixels too, which is faster and surer than her eyes
(Aiko 1.38): `[game.numbers.timer]`, the time until the next area starts to close,
`[game.numbers.closing]`, the time shown while it closes, and `[game.numbers.heading]`, the
degrees the player looks to. Each has a `box` (left, top, right, bottom), `count` when it
always has the same number of digits, and `digits`: a sample of each digit from 0 to 9, its
width and then its rows of 20 bits, five hex signs a row, 1 for a white pixel at 1920x1080.
[Apex Legends](../official/apex-pack/plugin.toml) has all three.

## 2. game.md

Up to seven parts, each under its own heading, in English (she speaks your
language anyway). Leave out what you do not need; other headings are refused.
All of it together: at most 6,000 characters, and apart from
that 1,500 for `# Record` and 4,000 for `# Characters`. She reads the first three at
every look, so every line costs time.

| Part | What goes there | Example |
|---|---|---|
| `# Screen` | Where things are and how to read them, above all what is easy to misread | "Bottom left: health is the red line. The blue one is experience, not mana." |
| `# Remind` | What is worth a word, and when | "A friend is down and it is quiet: help them up." |
| `# Quiet` | What she should never mention | "The map and the inventory. The score." |
| `# Tactics` | Mistakes that come back in a match, and what to do instead | "Dies alone in the jungle twice: go with the team." |
| `# Start` | How to play by who is in the squad, and which screens show it | "Two healers: long fights. The squad is shown before the map loads." |
| `# Record` | What to write down of a finished match, a line `- name: what it is` for each | "- place: the place of the team, a number" |
| `# Characters` | Who can be played, a line for each, with the name in every language of the game | "- Digger / Копатель" |

`# Tactics` and `# Start` are used only with the plugin **Watches you play**:
with it she follows the whole match. She advises in the calm, when a mistake has
shown at least twice, and offers one plan when a match begins. `# Start` needs
`aiko_api = ">=1.32,<2.0"`; she reads it only while a match begins.

`# Record` needs `aiko_api = ">=1.33,<2.0"`. After each match she fills in what it
names, from what she saw, and Watches you play keeps it in the journal of matches.
A thing she did not see stays empty, so name only what the screen shows at some
moment, and say under `# Screen` where. The page shows these names in the person's
language: map, mode, character, squad, place, kills, damage,
own_kills, own_damage, landing, cause, habit.
Any other name is shown as you wrote it. Kills and damage are those of the squad
together. `own_kills` and `own_damage` are the player's alone: Aiko finds them on the
page of results by the nickname on the player's card in her app (People, Accounts), and
leaves them empty without it. She fills in nine of these herself, from what stood on the
screen: map, mode, squad, place, kills, damage, own_kills, own_damage, landing. For the others say what to look for in the course.

`# Characters` needs 1.33 too. It is never sent to a model: by it Aiko tells a character
from a player's nickname, and drops the nickname. Without it she keeps every name she read.

Health, protection and ammunition need no line: the game shows them, and she
does not repeat it unless the player asks her to.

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
