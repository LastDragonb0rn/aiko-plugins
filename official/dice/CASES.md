# dice: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| DI1 | Roll | Test call: «брось кубик» / «два кубика» | Numbers 1-6, said aloud | voice | safe (remember=0) |
| DI2 | Coin | «подбрось монетку» | Heads or tails | voice | safe (remember=0) |
| DI3 | Pick one | «выбери: пицца, суши или бургер» | One of the options, never another | voice | safe (remember=0) |
