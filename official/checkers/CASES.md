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
| CK9 | The 3D board stays put | In 3D tap pieces and squares, also with a finger that slides a little; then «Повернуть доску», turn and zoom, «Закрепить вид»; start a new game with the other colour; leave and come back | Taps never turn the board. After «Повернуть доску» a drag turns it and plays no move; «Закрепить вид» keeps that view for new games, both colours and the next visit, apart from the one in Chess. No such button in 2D. The other table games have no turning camera. Owner 2026-12-22, as chess CH12; the first pin kept nothing before 1.4.4 | tablet, desktop | safe |
| CK10 | A turned board stays whole | 3D → «Повернуть доску», turn it slowly all the way round, «Закрепить вид»; again with the other colour | As chess CH13: whole, centred and above the buttons at every angle, no jump, no fading into the dark | tablet, phone, desktop | safe |
| CK11 | A turned board is lit and placed as well as a straight one | 3D → «Повернуть доску», all the way round, then as low as it goes, «Закрепить вид» | As chess CH14: no glare, clear of the sides, in the middle when seen from low down | tablet, phone | safe |
