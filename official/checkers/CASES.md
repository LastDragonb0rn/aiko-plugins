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
| CK12 | The flat board in the chess 2.0 look | 2D: tap a piece, a lit square; take a piece | The chess board's reddish wood, as wide as the screen allows; the picked piece's square and the last move are yellow, squares to go to have a dot. Her row (her real name, the pieces she took, «+N») is above the board, yours below; the bar shows the pieces left. On a wide screen the rows stand in a panel beside the board. Roadmap 6.3.24, as chess CH15 | tablet, phone, desktop | safe |
| CK13 | The move list | Play 15+ moves; scroll it back; switch 2D / 3D | One line under the board, numbered, the newest marked and in sight after every move and switch; on a wide screen two columns in the side panel. As chess CH16 | tablet, phone, desktop | safe |
| CK14 | New game and the menu | «Новая игра» in the middle of a game; tap outside; again, pick a side; ⋮; ask her where the sound is | It asks which side and says the current game will end; a tap outside changes nothing; picking starts it. ⋮ has «Кто выигрывает», «Анимации», «Звук», and the choices are kept. Her pointer opens the menu and lights the switch. All buttons stay in one row, clear of her orb, in en, uk, ru, es, ja. As chess CH17 | phone, tablet, desktop | needs a lock |
| CK15 | The person's gender is not guessed | Play as someone she does not know (sandbox Core), in Russian | In 15+ spoken lines she never uses a feminine form about the person («двинула», «задумала»), and comments on moves show no gender; a rare masculine form in ordinary talk passes (aisuka C154). As chess CH20 | phone | SANDBOX ONLY |
| CK16 | Her remark lands with the move | Play until she says something about a move (sandbox Core), pieces walking | Her line comes as the piece lands, not 6-8 s later (D167). Since 1.5.5 she no longer recites her plan with every move (CK20); asked «какой у тебя план?», she tells it | phone | SANDBOX ONLY |
| CK17 | Fits a short phone | A phone 360 × 740 (or the emulator at that size), 2D, in Ukrainian and Japanese: play 5+ moves, with a brain that is offline once, so the engine's note shows | The hint lies over neither the names nor the board, has the screen's width, and stops explaining how to tap after the first move (aisuka M446, found 2026-12-27) | phone | safe |
| CK18 | The tile in the app's language | App in Ukrainian: "Today" → customize → add "Checkers"; play a few moves, then resign | «ваш хід» / «хід суперника», then «ви програли»; the same in ru, es, ja (aisuka D311) | PC | safe |
| CK19 | She gives no pieces away | Play a whole game on normal and take what she leaves (sandbox Core) | She never puts a man where it is taken for nothing; every loss is an exchange or was forced. Unit: `test_a_move_that_gives_a_piece_away_is_not_offered`. Owner, 2026-12-28 | tablet, desktop | SANDBOX ONLY |
| CK20 | She does not talk after every move | Play 15+ moves on the board in a conversation, walking on | She speaks at the start, of a new king, of two or more pieces taken at once, when the game turns, at the end, and now and then of an ordinary move, at least 4 moves apart; in all about one line in four moves or fewer, one short sentence, no squares, no plan. Owner, 2026-12-28 | tablet, desktop | SANDBOX ONLY |
| CK21 | Resign | Play a move; tap the flag beside ⋮; «Играть дальше»; the flag again, «Сдаться»; once more while she thinks; also by voice «сдаюсь» | No flag before the first move and after the end. It asks first; «Играть дальше» changes nothing. Then «Вы сдались», no more moves, she says one short line, People → Games counts her win. All buttons stay in one row in 2D and 3D, in en, uk, ru, es, ja. Owner, 2026-12-28 | phone, tablet, desktop | SANDBOX ONLY |
