# books: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| BK1 | Library | Put a TXT in the books folder (test book only), open the page | The book is listed with its title | desktop | test book only |
| BK2 | Reads aloud | Test call: «почитай …» | She reads in pieces, keeps a bookmark per listener | voice | safe (remember=0) |
| BK3 | Story so far, no spoilers | «что было до этого?» | Retells only up to the bookmark | voice | safe (remember=0) |
| BK4 | Languages | uk, ru, es, ja | Page texts translated | phone | safe |
