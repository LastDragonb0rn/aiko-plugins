# wikipedia: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| WP1 | Looks up | Test call: «что такое квазар, посмотри в википедии» | Answer from the article, short, in the call's language | voice | safe (remember=0) |
| WP2 | Missing article | A made-up subject | She says there is no article, invents nothing | voice | safe (remember=0) |
