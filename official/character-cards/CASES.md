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
