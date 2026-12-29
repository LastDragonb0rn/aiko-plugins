# cat: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| CT1 | Feed and pet | Open the cat, feed, pet | It reacts; hunger and mood bars move | phone | writes the cat's state: sandbox or test then restore |
| CT2 | Gets hungry | Wait (or fake time in tests) | Hunger grows while away; she may mention it | phone | safe to observe |
| CT3 | Languages | uk, ru, es, ja | All texts translated | phone | safe |
| CT4 | The tile in the app's language | App in Ukrainian: "Today" → customize → add "Cat" | «спокійний», «голод 20 · нудьга 20»; no "(no name yet)"; the same in ru, es, ja (aisuka D311, needs a Core that knows `words`) | PC | safe |
| CT5 | Goes with the plugin | Name the cat, update from 1.0.3; then remove the plugin | The name is kept after the update; after the removal no `cat.json` is left in `~/.aiko/plugin-data` (test `test_it_lives_in_its_own_folder_and_an_older_cat_moves_in`) | PC | SANDBOX ONLY |
