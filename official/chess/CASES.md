# chess: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| CH1 | Opens from Apps | Apps → Chess | The board opens; score line vs her when games were played | phone, tablet, desktop | safe |
| CH2 | Mini players carry pieces | Make a move in 3D | The little player walks along the lines, lifts and places the piece; captures shatter | tablet, desktop | safe |
| CH3 | Her move | Make a legal move | Her move from her brain in 1-5 s; check and mate always commented | phone, tablet | safe (leave unfinished) |
| CH4 | Castling, en passant, promotion | Play into each | Each is legal and animated (rook leg in castling) | tablet | safe |
| CH5 | 2D / 3D | Toggle and reopen | Remembered per device; phones start flat | phone, tablet | safe |
| CH6 | Who is winning | Play some moves | Bar beside the board moves after each move | tablet | safe |
| CH7 | Sound switch | Turn Sound off | No move sounds; remembered | phone | safe |
| CH8 | Languages | uk, ru, es, ja | All texts translated, nothing cut | phone | safe |
| CH9 | Survives update and restart | Update from store / restart Core mid-game | Same position (game.json kept) | phone | needs a lock |
| CH10 | Result is kept | Mate or resign (sandbox Core only) | People → Games counts it | phone | SANDBOX ONLY |
