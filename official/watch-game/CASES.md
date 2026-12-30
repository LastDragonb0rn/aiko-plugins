# watch-game: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). An emulator run never finishes a game or writes
anything on the owner's real Core: rows marked SANDBOX ONLY need a sandbox Core,
rows marked OWNER need the owner's hardware. Every bug found becomes a new row
and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| WG1 | The first time | Install the plugin, press «Set up» on its page | OBS is fetched with a moving bar, checked and started; no OBS window, question or tray icon to deal with; the page says «Waiting for a game» | Windows PC with the app | safe |
| WG2 | «Let's play» | Say «let's play», then «let's play» with the name of an installed game | OBS starts; with a name the game starts too; the page shows the live picture; «What she sees» shows OBS | Windows PC | safe |
| WG3 | Any game | Open a window game, a borderless one and a full-screen one that no list names | Each is found by itself and seen, or the page says there is no picture and what helps | Windows PC | safe |
| WG4 | Nothing but the game | While she watches, bring a private window (a chat) over the game; minimize the game | The chat is never in the picture: the game's own window or nothing | Windows PC | safe |
| WG5 | She speaks up herself | Play for ten minutes without a word to her | Hints come by themselves after a fight or a new screen, no more often than chosen; never over somebody's talk | Windows PC | safe |
| WG6 | Changes by voice | «Give me more hints», «start by yourself when I open a game» | The page opens with the change lit up; «Undo» takes it back | PC, phone | SANDBOX ONLY |
| WG7 | Enough | «Stop watching» in the middle of a game, with starting by itself on | OBS closes, the earlier choice of what she sees is back, she does not start again until that game is left | Windows PC | safe |
| WG8 | A crash | End OBS in the Task Manager twice; close the Aiko app while she watches | OBS comes back by itself; with the app closed no OBS of ours stays running | Windows PC | safe |
| WG9 | The person's own OBS | Have your own OBS open and streaming while she watches | It keeps working, its scenes and settings are untouched | Windows PC | safe |
| WG10 | The cost | Run `testcases/e2e/watch_game/measure.py` (aisuka) | At most 5 % fewer frames a second in window, borderless and full screen | Windows PC | safe |
| WG11 | From a phone | Open the page on a phone while the PC with the game is on, then off | The same page and buttons; with the PC off it says to open the app there | phone | safe |
| WG12 | Nobody else | A friend says «let's play» in Discord | She does not start anything on the owner's PC | cloud tests | safe |
| WG13 | A game with no place in the taskbar | Open a borderless game that Alt+Tab does not list, in front | After about ten seconds she sees it, taken as its screen, and only while it is in front | Windows PC | safe |
| WG14 | Not allowed to see | On a new Core (seeing the screen is off) open the page | It says so first and where to allow it; the button there is enough, no settings file | PC, phone | SANDBOX ONLY |
| WG15 | Enough means enough | After «that is enough» use the computer for five minutes | She does not look at the screen or talk about it, unless she was asked to watch the screen before the game | Windows PC | safe |
| WG16 | Install when OBS is there already | With OBS fetched and a game watched, ask for the install again (two devices with the page open) | Nothing is fetched, she goes on watching, no problem on the page | Windows PC | SANDBOX ONLY |
| WG17 | A match is written down | Play a match to its results, once with a game pack and once in a game without one | Within two minutes the page shows it under its game: date, how it ended, minutes, and with the pack what the pack names; what was not seen is absent; no nicknames | Windows PC | OWNER |
| WG18 | Correct by voice | «The last match was a second place», «we landed at the lake», then «strike that match out» | The page shows the change by itself; only that match and that thing change; the deleted one is gone | PC, phone | SANDBOX ONLY |
| WG19 | The journal is the person's | Turn «Write matches down» off and play a match; delete one match and all of a game; update the plugin; remove it and choose to keep the data, install it again | Nothing new while off; a deletion asks once more; after an update and after coming back the matches are there | PC, phone | SANDBOX ONLY |
| WG20 | Ask about the matches | «How did I play today?» | Only what the journal holds, with the number of matches; nobody but the owner is told | cloud tests | safe |
| WG21 | OBS does not slow a game's start | Say «let's play», start a heavy game, note its frames a second in the first minutes; close it and start it again; with «Start with a game» on as well | `obs64.exe` is not there until the game has run about a minute and a half, then she sees the game; it is gone when the game closes; the frames are the same as without the plugin. Found by the owner 2026-12-29: 30 frames a second when OBS was on before the game | Windows PC | safe |
| WG22 | Enough holds over a glance away | «Start with a game» on; in the game say «stop watching the screen», then switch to another window and back a few times | OBS stays closed until «let's play», another game, or ten minutes away from this one. Found 2026-12-29: it was back after 3 seconds | Windows PC | safe |
| WG23 | «Stop watching» over the orb closes OBS | OBS on, a game watched; press the source label over her orb, then «Stop watching» | Within ten seconds OBS is gone from the Task Manager, and it stays gone with «Start with a game» on. Found 2026-12-29: only her looks stopped, OBS went on | Windows PC | safe |
| WG24 | She says OBS is off only when it is | «Turn OBS off», «enough» | She answers once the PC has said that OBS is closed; when it does not say so, she says that she does not know | cloud tests | safe |
| WG25 | OBS never takes the front from the game | Beside a window that logs its messages: press a key, start OBS within a second, touch nothing for 15 s; ten times | The window is never told that it lost the front (no `WM_ACTIVATEAPP`, no `WM_KILLFOCUS`). **FAILS, no fix known** (2026-12-30): the hidden window of OBS takes it for 60 to 110 ms and `door.lua` hands it back. The PC is in one of two states: in one every start loses the front, in the other none does. No start flag helps, nor does creating OBS asleep and waking it 8, 20 or 60 s later (lost 12 of 12 there). WG21 leaves one such start in a game, not many. That it makes a game slow is not proven | Windows PC | safe |
