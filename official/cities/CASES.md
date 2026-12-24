# cities: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| CI1 | Starts by voice | Test call: «давай сыграем в города» | She explains the rules in one or two lines and starts | voice | safe (remember=0) |
| CI2 | A turn each | Play three turns | She checks each answer, plays her own, never repeats | voice | safe (remember=0) |
| CI3 | Stop | «хватит» / «давай закончим» | She ends the game and says the score | voice | safe (remember=0) |
| CI4 | Wrong letter | Say a city on the wrong letter | She says which letter it must start with | voice | safe (remember=0) |
| CI5 | No Russian cities from her | Play ten turns in Russian | She opens with and answers by cities outside Russia; a player may name any | voice | safe (remember=0) |
| CI6 | Cities only when asked for | Open checkers in the app with her in a conversation (sandbox Core) and say «Сейчас поиграем» | She goes on with the open game; Cities starts only when asked for by name or as a word game. Live check 2026-12-24 (aisuka 6.5.5): she started Cities over open checkers and dominoes |
