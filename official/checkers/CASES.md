# checkers: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| CK1 | Opens from Apps | Apps → Checkers | The board opens; score line vs her | phone, tablet, desktop | safe |
| CK2 | Forced capture | Leave a capture available | Only capturing moves are allowed; multi-jumps continue | phone | safe |
| CK3 | King | Reach the last row | The piece becomes a king and moves far | phone | safe |
| CK4 | Her move | Make a move | Her move from her brain in 1-5 s | phone, tablet | safe (leave unfinished) |
| CK5 | 2D / 3D | Toggle and reopen | Remembered; phones start flat | phone, tablet | safe |
| CK6 | Languages | uk, ru, es, ja | All texts translated | phone | safe |
| CK7 | Survives update and restart | Update / restart mid-game | Same position | phone | needs a lock |
| CK8 | Result is kept | Finish a game (sandbox Core only) | People → Games counts it | phone | SANDBOX ONLY |
