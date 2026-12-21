# game-body: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| GB1 | Plays a game | On the gaming PC: «поиграй сама в …» | She plays with keyboard and mouse, talks about it, stops on Stop / double Esc | gaming PC | OWNER: needs the gaming PC and a game |
