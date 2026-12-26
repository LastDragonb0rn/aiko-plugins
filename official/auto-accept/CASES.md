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
| AA3 | Apex: she only calls | Unit tests: a lobby that stands still, then a loading screen; a green block in the lobby; a chat window in front | One call, no click ever, and the watch ends | cloud tests | safe |
| AA4 | Apex, live | On the gaming PC open the Apex lobby, press Ready, ask «скажи, когда начнётся матч в Apex», step away | She says she will call and press nothing; when the lobby gives way to the match she calls within 10 s, in time for the choice of a legend; no call while the queue runs | gaming PC | OWNER: needs a real game |
