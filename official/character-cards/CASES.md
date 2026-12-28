# character-cards: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| CC1 | Import a card | Upload a sample PNG card (sandbox Core) | 18+ warning tick first; the character appears in Characters | desktop | SANDBOX ONLY: adds a character |
| CC2 | Remove | Remove the imported card | It disappears from Characters | desktop | SANDBOX ONLY |
| CC3 | A wrong file is explained in the app's language | In Ukrainian: tick the box, choose a picture without a card inside | «Цей файл не є карткою персонажа…» in red; a good card afterwards is announced in plain colour. Found 2026-12-28: the reason was English, the good news red, the page English for es and ja | desktop | SANDBOX ONLY |
| CC4 | Remove the character she is right now | Switch to the imported character, press Remove on the page | She is the default character again at once (Core: aisuka C300) | desktop | SANDBOX ONLY |
