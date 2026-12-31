# cards: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| CD1 | Opens from Apps | Apps → Poker / Durak | The lobby opens with «Just the two of us», «Friends at my place», «At a friend's»; the score line «You N : M Aiko» when games were played | phone, tablet, desktop | safe |
| CD2 | Just the two of us | Tap «Just the two of us» | The table opens with her seated, no empty lobby flash; the game starts once | phone, tablet, desktop | safe (leave unfinished) |
| CD3 | Her move | Make a legal move | Her move comes in 1-5 s from her brain (the page says when the engine moved instead); she comments now and then, by name and formal address | phone, tablet | safe (leave unfinished) |
| CD4 | Illegal move refused | Try an illegal move | Nothing changes and the page says why in plain words | phone | safe |
| CD5 | 2D / 3D | Tap the 2D/3D button, reopen the game | The view switches; the choice is remembered on this device; phones start flat | phone, tablet | safe |
| CD6 | Who is winning | Play a few moves | The bar shows who leads and moves after each turn; she can say the same when asked «как у нас дела?» | phone, tablet | safe |
| CD7 | Languages | Switch the app to uk, ru, es, ja and open the game | Every label, hint and status is in that language; nothing cut or overlapping | phone | safe |
| CD8 | Back | System Back during a game, then Apps → the game | Back goes to Apps; the game is where it was | phone | safe |
| CD9 | Survives a Core restart | Restart Core mid-game, reopen | The same position, her turn played if it was hers | phone | needs a lock + nobody talking |
| CD10 | Survives a plugin update | Update the plugin from the store mid-game | The page reloads with the same game (a fresh game only when the code changed) | phone | only with an update available |
| CD11 | Friends join | Second device: «At a friend's» → ask to join; owner device approves | Both see the same table; each sees only their own hidden things | two emulators | safe (leave unfinished) |
| CD12 | Result is kept | Finish a game (sandbox Core only) | The People card's Games tab and the lobby score count it | phone | SANDBOX ONLY: writes a result |
| CD13 | Poker and durak | Pick each game in the lobby | Each deals correctly; her hand is never shown | phone, tablet | safe |
| CD14 | Cards named in words | Durak and hold'em with her in a conversation (sandbox Core), 5+ of her lines about cards on the table | She names cards as words («десятка червей», «король треф»), never as codes. Live check 2026-12-24 on develop (aisuka D220): «Кд уже лёг на Тип», «Th», «Kc» read out |
| CD15 | Her own attack is hers | Durak with her in a conversation (sandbox Core), 5 of her attacks | She speaks of her own attacking card as hers, never as the person's pressure. Live check 2026-12-24 (aisuka): «Десятка пиковая, ну ты и давишь» about a card she put down herself, three times |
| CD16 | Fits a short phone | A phone 360 × 740 (or the emulator at that size), 2D, in Ukrainian and Japanese: play 5+ moves, with a brain that is offline once, so the engine's note shows | Durak: cards and the deck's line are whole inside the table's edge, smaller when they do not fit (aisuka M446, found 2026-12-27) | phone | safe |
| CD17 | The host ends a half-played game | A few moves with her; ✕ at the top, wait 5 s; ✕ again and «End the game?»; a friend opens the table | Only the host has ✕. The question goes away by itself; the second press ends the game with no winner, the score stays, and the friend can sit down (aisuka M448; needs a Core from 2026-12-27 on, an older one shows no ✕) | phone, desktop | safe |
| CD18 | The last beat is seen | Durak with her: throw in a card so that nothing in your hand fits after she beats it (or the sixth card); do it in 2D and 3D; also a bout she takes, a bout you beat, and the last bout of the game | The cards that ended the bout stay on the table 2.5 s with «Beaten: the cards leave the table» (or who takes them), then her next attack or the lobby comes. The rank and suit of the beaten card are readable under the card that beat it. A table you have already looked at that long goes at once when you press «Beaten». Owner, 2026-12-28: the second card he threw in was beaten and swept off in the same second (0.04 s in the log, four times in one game) | phone, tablet, desktop | safe (leave unfinished) |
| CD19 | She knows what she beat | The same bout with her in a conversation (sandbox Core) | Her line fits the bout: she names neither her own card as yours nor the wrong side as beaten. The news says which card she beat and that the bout ended; before, her beat and her next attack came as one bout. When nothing is left to beat she does not ask for a beat, her win is told as a win, and nothing shows a guess at the person's gender (live check 2026-12-29). Found in the owner's game of 2026-12-28 | phone, desktop | SANDBOX ONLY |
| CD20 | She reads the scores the right way round | Durak or poker with her in a conversation (sandbox Core), 5+ of her lines about the counts (cards in hand, chips, who attacks, who is the durak/won) | She never swaps her own count with the person's: her side is first person in what she reads («I 5, Назар 6», «I attack», «I am the durak», «I won every chip»), the others by name; nothing she reads about her own side says «you»/«your». Owner's home PC, 2026-12-31: durak reported her five cards as the person's and the person's six as hers (same as aisuka D180 in battleship) | phone, desktop | SANDBOX ONLY |
