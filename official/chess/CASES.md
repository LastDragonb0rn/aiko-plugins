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
| CH3 | Her move | Make a legal move | Her move from her brain in 2-7 s; check and mate always commented | phone, tablet | safe (leave unfinished) |
| CH4 | Castling, en passant, promotion | Play into each | Each is legal and animated (rook leg in castling) | tablet | safe |
| CH5 | 2D / 3D | Toggle and reopen | Remembered per device; phones start flat | phone, tablet | safe |
| CH6 | Who is winning | Play some moves; ⋮ → «Who is winning» off and on | The bar and both percentages move after each move, in 2D and 3D; off hides them all | tablet | safe |
| CH7 | Sound switch | ⋮ → Sound off | No move sounds; remembered | phone | safe |
| CH8 | Languages | uk, ru, es, ja | All texts translated, nothing cut | phone | safe |
| CH9 | Survives update and restart | Update from store / restart Core mid-game | Same position (game.json kept) | phone | needs a lock |
| CH10 | Result is kept | Mate or resign (sandbox Core only) | People → Games counts it | phone | SANDBOX ONLY |
| CH11 | A draw says why | Reach a stalemate (black: king h8; white: king c3, rook d7, knight f6, bishop g8, pawns d5 f5 h5 h2; black to move), then a game down to bare kings | «Ничья: пат. Ходить некуда, но шаха королю нет»; «Ничья: фигур не хватает, чтобы поставить мат»; asked why, she explains the same and never calls it a mate. In en, uk, ru, es, ja. Owner 2026-12-22: a bare «Ничья» read as a missed checkmate | tablet, phone | SANDBOX ONLY |
| CH12 | The 3D board stays put | In 3D tap pieces and squares, also with a finger that slides a little; then «Повернуть», turn and zoom, «Закрепить»; start a new game with the other colour; leave and come back | Taps never turn the board. After «Повернуть» a drag turns it and plays no move; «Закрепить» keeps that view for new games, both colours and the next visit. No such button in 2D. Tester 2026-12-23 (2.1.0, phone): the first «Закрепить» kept nothing, a new game came back straight (test `CH12: the first pinned view is kept`) | tablet, desktop | safe |
| CH13 | A turned board stays whole | 3D → «Повернуть», turn it slowly all the way round, «Закрепить»; again with the other colour | At every angle all four corners are on screen, in the middle and above the buttons; nothing jumps as the turn begins; the far side does not fade into the dark, on a phone either. Tester 2026-12-23: the h file ran off the right edge | tablet, phone, desktop | safe |
| CH14 | A turned board is lit and placed as well as a straight one | 3D → «Повернуть», all the way round, then as low as it goes, «Закрепить» | No white or grey-pink glare at any angle; the board keeps clear of the sides; seen from low down it stands in the middle of the screen, not at the top. Emulator 2026-12-23 | tablet, phone | safe |
| CH15 | The flat board of chess 2.0 | 2D: tap a piece, a lit square; get into check | Same reddish wood as the 3D board, as wide as the screen allows; the picked piece's square and the last move are yellow, squares to go to have a dot, a capture a ring, the king in check is red. Her row is above the board, yours below: name, taken pieces, «+N», chance. Owner's pick 2026-12-23 | tablet, phone, desktop | safe |
| CH16 | The move list | Play 15+ moves; scroll it back; switch 2D / 3D | One line under the board, numbered, pieces as pictures, the newest marked and in sight after every move and switch; on a desktop two columns in the side panel | tablet, phone, desktop | safe |
| CH17 | New game and the menu | «Новая игра» in the middle of a game; tap outside; again, pick a side; ⋮; ask her where the sound is | It asks which side and says the current game will end; a tap outside changes nothing; picking starts it. ⋮ has three switches. Her pointer opens the menu and lights the switch. All buttons stay in one row and clear of her orb, in en, uk, ru, es, ja | phone, tablet, desktop | needs a lock |
| CH18 | She gives nothing away | Play 20+ moves on normal, attacking her pieces; again on easy | No piece is left to be taken for nothing or for a pawn, no guarded pawn or piece is taken with a bigger one; she may still lose a piece to a plan several moves long. Her moves are her model's (no «engine moved» mark), in 2-7 s. Owner 2026-12-23: on normal she gave a queen, two bishops and two knights in 13 moves (test `test_the_blunders_of_the_owners_game_are_not_offered_again`) | tablet, phone | safe (leave unfinished) |
| CH19 | She does not shuffle | Play 25+ quiet moves on normal without attacking | She never moves the same piece there and straight back again, unless it takes something or has to leave. Live check 2026-12-23: a knight went there and back eight times | tablet | safe (leave unfinished) |
| CH20 | The person's gender is not guessed | Play as someone she does not know (sandbox Core), in Russian | In 15+ spoken lines she never uses a feminine form about the person («двинула», «задумала»), and comments on moves show no gender; a rare masculine form in ordinary talk passes (aisuka C154); the queen is «твой ферзь». Live checks 2026-12-23: «ты двинула ладью»; on 2.1.2 «что ты задумала», «ты снял коня», «твоя ферзь» | phone | SANDBOX ONLY |
