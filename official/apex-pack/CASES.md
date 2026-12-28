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
