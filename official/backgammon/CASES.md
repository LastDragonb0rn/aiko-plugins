# backgammon: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| BG1 | Opens from Apps | Apps → Backgammon | The lobby opens with «Just the two of us», «Friends at my place», «At a friend's»; the score line «You N : M Aiko» when games were played | phone, tablet, desktop | safe |
| BG2 | Just the two of us | Tap «Just the two of us» | The table opens with her seated, no empty lobby flash; the game starts once | phone, tablet, desktop | safe (leave unfinished) |
| BG3 | Her move | Make a legal move | Her move comes in 1-5 s from her brain (the page says when the engine moved instead); she comments now and then, by name and formal address | phone, tablet | safe (leave unfinished) |
| BG4 | Illegal move refused | Try an illegal move | Nothing changes and the page says why in plain words | phone | safe |
| BG5 | 2D / 3D | Tap the 2D/3D button, reopen the game | The view switches; the choice is remembered on this device; phones start flat | phone, tablet | safe |
| BG6 | Who is winning | Play a few moves | The bar shows who leads and moves after each turn; she can say the same when asked «как у нас дела?» | phone, tablet | safe |
| BG7 | Languages | Switch the app to uk, ru, es, ja and open the game | Every label, hint and status is in that language; nothing cut or overlapping | phone | safe |
| BG8 | Back | System Back during a game, then Apps → the game | Back goes to Apps; the game is where it was | phone | safe |
| BG9 | Survives a Core restart | Restart Core mid-game, reopen | The same position, her turn played if it was hers | phone | needs a lock + nobody talking |
| BG10 | Survives a plugin update | Update the plugin from the store mid-game | The page reloads with the same game (a fresh game only when the code changed) | phone | only with an update available |
| BG11 | Friends join | Second device: «At a friend's» → ask to join; owner device approves | Both see the same table; each sees only their own hidden things | two emulators | safe (leave unfinished) |
| BG12 | Result is kept | Finish a game (sandbox Core only) | The People card's Games tab and the lobby score count it | phone | SANDBOX ONLY: writes a result |
| BG13 | Dice and bearing off | Play until a checker can bear off | Only legal moves for the dice are offered; doubles move four times | phone | safe |
| BG14 | Fits a short phone | A phone 360 × 740 (or the emulator at that size), 2D, in Ukrainian and Japanese: play 5+ moves, with a brain that is offline once, so the engine's note shows | The whole board is under the seat tags, also when the note appears after a move (aisuka M446, found 2026-12-27) | phone | safe |
| BG15 | The host ends a half-played game | A few moves with her; ✕ at the top, wait 5 s; ✕ again and «End the game?»; a friend opens the table | Only the host has ✕. The question goes away by itself; the second press ends the game with no winner, the score stays, and the friend can sit down (aisuka M448; needs a Core from 2026-12-27 on, an older one shows no ✕) | phone, desktop | safe |
| BG16 | Tall stacks and three at the table | A phone 360 × 740, 2D in Ukrainian: look at the stack of fifteen; a friend sits down as the third; then 3D | Five checkers and the number are whole; with three the board gets smaller, under the tags, its lower edge visible; 3D shows the whole board and tray under the tags (aisuka M449, found 2026-12-27) | phone | safe |
| BG17 | She reads the race the right way round | Nardy with her in a conversation (sandbox Core), 5+ of her lines about pips, checkers borne off, who leads, whose move | She never swaps her own side with the person's: her side is first person in what she reads («My side», «I and Nazar», «Next to move: I»), the other side by name; nothing she reads about her own side says «you»/«your side». Same family as aisuka D180 (battleship) and CD20 (cards); owner's home PC, 2026-12-31: nardy gave «Your side: 264 pips», at risk of the same swap | phone, desktop | SANDBOX ONLY |
