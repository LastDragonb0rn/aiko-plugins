# quiz: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| QZ1 | Starts by voice | Test call: «давай сыграем в викторину» | She explains the rules in one or two lines and starts | voice | safe (remember=0) |
| QZ2 | A turn each | Play three turns | She checks each answer, plays her own, never repeats | voice | safe (remember=0) |
| QZ3 | Stop | «хватит» / «давай закончим» | She ends the game and says the score | voice | safe (remember=0) |
| QZ4 | Topic | «викторину про космос» | Questions are on that topic; score kept per player | voice | safe (remember=0) |
