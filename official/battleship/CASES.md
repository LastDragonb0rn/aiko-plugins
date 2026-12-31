# battleship: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| BS1 | Opens from Apps | Apps → Battleship | The lobby opens with «Just the two of us», «Friends at my place», «At a friend's»; the score line «You N : M Aiko» when games were played | phone, tablet, desktop | safe |
| BS2 | Just the two of us | Tap «Just the two of us» | The table opens with her seated, no empty lobby flash; the game starts once | phone, tablet, desktop | safe (leave unfinished) |
| BS3 | Her move | Make a legal move | Her move comes in 1-5 s from her brain (the page says when the engine moved instead); she comments now and then, by name and formal address | phone, tablet | safe (leave unfinished) |
| BS4 | Illegal move refused | Try an illegal move | Nothing changes and the page says why in plain words | phone | safe |
| BS5 | 2D / 3D | Tap the 2D/3D button, reopen the game | The view switches; the choice is remembered on this device; phones start flat | phone, tablet | safe |
| BS6 | Who is winning | Play a few moves | The bar shows who leads and moves after each turn; she can say the same when asked «как у нас дела?» | phone, tablet | safe |
| BS7 | Languages | Switch the app to uk, ru, es, ja and open the game | Every label, hint and status is in that language; nothing cut or overlapping | phone | safe |
| BS8 | Back | System Back during a game, then Apps → the game | Back goes to Apps; the game is where it was | phone | safe |
| BS9 | Survives a Core restart | Restart Core mid-game, reopen | The same position, her turn played if it was hers | phone | needs a lock + nobody talking |
| BS10 | Survives a plugin update | Update the plugin from the store mid-game | The page reloads with the same game (a fresh game only when the code changed) | phone | only with an update available |
| BS11 | Friends join | Second device: «At a friend's» → ask to join; owner device approves | Both see the same table; each sees only their own hidden things | two emulators | safe (leave unfinished) |
| BS12 | Result is kept | Finish a game (sandbox Core only) | The People card's Games tab and the lobby score count it | phone | SANDBOX ONLY: writes a result |
| BS13 | Placing ships | Auto-place, then drag one ship | Ships never touch; labels never cover the sea | phone, tablet | safe |
| BS14 | Two seas on a phone | Open on a phone | The seas stack and both fit; aim and Fire reachable with a thumb | phone | safe |
| BS15 | She knows what each shot did | Play 6+ shots with her in a conversation (sandbox Core): hits, a sunk ship, misses | What she says about her shots and yours matches the board: a hit is a hit, a miss a miss. Live check 2026-12-24 on develop (aisuka D219): «три мимо» after a hit, a sunk ship and one miss; she was told only the cells |
| BS16 | Fits a short phone | A phone 360 × 740 (or the emulator at that size), 2D, in Ukrainian and Japanese: play 5+ moves, with a brain that is offline once, so the engine's note shows | Their sea has cells of about 22 px, yours is a small map beside it; no button, tag or letter lies over a sea (aisuka M446, found 2026-12-27) | phone | safe |
| BS17 | The host ends a half-played game | A few moves with her; ✕ at the top, wait 5 s; ✕ again and «End the game?»; a friend opens the table | Only the host has ✕. The question goes away by itself; the second press ends the game with no winner, the score stays, and the friend can sit down (aisuka M448; needs a Core from 2026-12-27 on, an older one shows no ✕) | phone, desktop | safe |
| BS18 | She reads the fleet counts the right way round | Play with her in a conversation at different scores; ask «сколько у меня кораблей?» and «кто выигрывает?» | She gives the real counts and never swaps them: her own side is first person («My fleet», «I am ahead»), the other side is named. Found on the home PC 2026-12-31 (aisuka D180): the readout said «Your side's fleet» for her own side, and she, speaking to the person, read «your» as the person's and swapped the numbers |
