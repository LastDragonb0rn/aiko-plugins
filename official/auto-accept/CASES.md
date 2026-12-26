# auto-accept: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| AA1 | Finds Accept | Unit test picture of a CS2/Dota match-found window | The green Accept is found within a few pixels | cloud tests | safe |
| AA2 | Real match | Owner queues a real match and steps away | She presses Accept | gaming PC | OWNER: needs a real game |
| AA3 | Apex: she only calls | Unit tests: a lobby that stands still, then a loading screen; a green block in the lobby; another window in front; a switch to a browser that the PC reports 5 s late | One call, no click ever, and the watch ends | cloud tests | safe |
| AA4 | Apex, live | On the gaming PC open the Apex lobby, press Ready, leave the game in front, ask «скажи, когда начнётся матч в Apex», step away | She says she will call and press nothing; when the lobby gives way to the match she calls within 15 s, in time for the choice of a legend; no call while the queue runs | gaming PC | OWNER: needs a real game |
| AA5 | Apex not from Steam | Unit tests: Apex is not in the PC's game list; the owner names it, or presses «Apex: call me» on the card | She only calls, no click even on a green block | cloud tests | safe |
| AA6 | Apex, black picture | Unit test: the game's picture is black (exclusive full screen) | She says once that the game needs a borderless window; the black is not taken for the lobby | cloud tests | safe |
| AA7 | Apex from the EA app, not named | Unit tests: «прими матч» with Apex the PC does not list and a green block on its screen; the same once the app recognises it and another window is in front | Core refuses the click (D264 in Aiko's cases), she goes over to calling; the other window is no match | cloud tests | safe |
