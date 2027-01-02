# apex-pack: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). Rows marked OWNER need the owner's own match:
nobody else starts this game. Every bug found becomes a new row and, where code
can check it, a failing test first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| AP1 | The pack is found | Install it, start watching the game | Core's log says the game has a game pack (apex-pack); in any other game there is no such line | Windows PC | safe |
| AP2 | Stills of the game | Core's `testcases/e2e/check_game_help.py <folder> --game "Apex Legends" --pack <this folder>` with public stills | No fewer true hints than without the pack, no false one on full bars, silence in menus | any | safe |
| AP3 | A real match | Play a match with Watches you play | Hints name what is on the screen; advice names a mistake that did come back in this match; silence in the lobby and while spectating | Windows PC | OWNER |
| AP4 | The plan at the start | Play from the choice of characters with Watches you play; also stills of the choice, of the three of the squad and of the champion squad through `check_game_help.py` | One plan that names what this very squad is good at; legends and classes are right; the champion squad is taken into account when it was shown | Windows PC | OWNER |
| AP5 | Nothing the game says itself | A match with low shield, health and ammunition | No "heal", "recharge", "reload" | Windows PC | OWNER |
| AP6 | Where to stand, when to leave | The timer runs, it is quiet, the player stands low or in the open; then a teammate falls with two or three enemies near | One place by its look on the screen or the map, inside the next ring; then "leave, that way" while there is a way out; silent when well placed or when the numbers are even | Windows PC | OWNER |
| AP7 | The record of a match | With Watches you play 1.1: a match from the lobby to its results | In the journal: map, mode, squad, place, kills and damage of the squad, landing; what was not on a look is empty, nothing guessed, no nickname | Windows PC | OWNER |
| AP8 | The player's own numbers | The nickname in Apex is on the owner's card in the Aiko app (People, Accounts); a match to its results | In the journal your kills and your damage beside the squad's, as on the page; without the nickname only the squad's. No other nickname is there. Found 2026-12-29 | live | safe |
| AP9 | The next ring, not «the ring» | In a match stand inside the ring and inside the white circle of the next; then outside of that circle; then with no circle on the small map | Silent about the ring in the first and the last; in the second «the next ring», with the way. Found by the owner 2026-12-30: sent «to the ring» while in it (Aiko's C433) | Windows PC | OWNER |
| AP10 | «Go to the next ring» when it is true | Full screen at 1920x1080 or more, with Watches you play: about half a minute before the ring closes stand outside the white circle, not going there; the same inside it; the same looking through a drone | Outside she says it once, with the way (Core's log: «[outside the next area]»); inside and by drone nothing. On a real match of 2026-12-30 nearly every true reminder was refused, for the thin orange line from the arrow was not seen (Aiko's C453) | Windows PC | OWNER |
| AP11 | The next ring in time, and which way | As AP10, two rounds in a row, looking away from the next ring | One word some 40 to 12 s before the ring closes, with the side it lies on (left, right, ahead, behind), true at that moment; nothing once it closes | Windows PC | OWNER |
| AP12 | The last one of the squad | In a match lose both teammates for good and play on alone; ask for a hint | No «wait for your teammates», «go in together» or cover by them: what helps one alone (cover, a way round, the beacon when their banners are with you). Found on 2027-01-02: «Дождитесь своих, сэр, и заходите вместе» twice with nobody left (Aiko's C553) | Windows PC | OWNER |
| AP13 | A knocked teammate, with the way | A teammate is knocked near a rock or a house | One phrase that names from where to come, while they still lie there; never only «pick them up» (Aiko's C555) | Windows PC | OWNER |
