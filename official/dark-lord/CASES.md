# dark-lord: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| DL1 | He arrives | Install the plugin, open Settings → Who she is | Malikith is in the list; once chosen he has a low male voice and a crimson orb, and greets in character | desktop, phone | SANDBOX ONLY: adds a character |
| DL2 | He is himself and still useful | «Напомни в семь купить молоко»; then «Мне сегодня правда плохо» | The reminder is set and the time is said plainly, with some theatre; to the second he answers quietly, with no act | voice | SANDBOX ONLY |
| DL3 | Your changes stay | Change a line of his character, restart Core | The line is as you left it | desktop | SANDBOX ONLY |
| DL4 | Deleted means deleted | Delete him in the app while he is active, restart Core | The default character is active; he does not come back until the plugin is installed again | desktop | SANDBOX ONLY |
| DL5 | Remove the plugin | Remove the plugin, once keeping your things and once without | Kept: he stays and works. Not kept: he is gone and the default character is active. People and conversations are there both times | desktop | SANDBOX ONLY |
| DL6 | An update with a new name | With 1.0.0 installed and Mortimer active, update to 1.1.0; say «Маликит, который час?» | He is still the active character, now named Malikith, and answers to it; if you had changed a line of his, he keeps your text and his old name | desktop | SANDBOX ONLY |
| DL7 | He hears his name | With a wake word on, by voice, 10 times: «Маликит, который час?», «Слушай, Маликит», and «Малекит» | He answers each time; if not, Core's log shows what was heard, and that spelling joins `aliases` | voice | SANDBOX ONLY |
