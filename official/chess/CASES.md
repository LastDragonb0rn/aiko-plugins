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
| CH11 | A draw says why | Reach a stalemate (black: king h8; white: king c3, rook d7, knight f6, bishop g8, pawns d5 f5 h5 h2; black to move), then a game down to bare kings | «Ничья: пат. Ходить некуда, но шаха королю нет»; «Ничья: фигур не хватает, чтобы поставить мат»; asked why, she explains the same and never calls it a mate. In en, uk, ru, es, ja. Owner 2026-12-22: a bare «Ничья» read as a missed checkmate | tablet, phone | SANDBOX ONLY |
| CH12 | The 3D board stays put | In 3D tap pieces and squares, also with a finger that slides a little; then «Повернуть доску», turn and zoom, «Закрепить вид»; start a new game with the other colour; leave and come back | Taps never turn the board. After «Повернуть доску» a drag turns it and plays no move; «Закрепить вид» keeps that view for new games, both colours and the next visit. No such button in 2D | tablet, desktop | safe |
| CH13 | A turned board stays whole | 3D → «Повернуть доску», turn it slowly all the way round, «Закрепить вид»; again with the other colour | At every angle all four corners are on screen, in the middle and above the buttons; nothing jumps as the turn begins; the far side does not fade into the dark, on a phone either. Tester 2026-12-23: the h file ran off the right edge | tablet, phone, desktop | safe |
| CH14 | A turned board is lit and placed as well as a straight one | 3D → «Повернуть доску», all the way round, then as low as it goes, «Закрепить вид» | No white or grey-pink glare at any angle; the board keeps clear of the «who is winning» bar and the sides; seen from low down it stands in the middle of the screen, not at the top. Emulator 2026-12-23 | tablet, phone | safe |
