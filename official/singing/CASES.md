# singing: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). Use a test song you may use, never publish the
result. Rows marked SANDBOX ONLY need a sandbox Core. Every bug found becomes a new
row and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| SG1 | With and without | Look at Apps; install the plugin, look again, open Songs, then the list; turn it off, on; ask her to sing while it is off | Without it: no Songs card, no player, she says she cannot sing. With it: the card, and «Learn a new song» first in the list. Off hides all of it, on brings it back with the songs | desktop, phone | safe |
| SG2 | The models | Press it, press Download | The size is said first, then percent goes up; Stop stops, a second Download goes on from there; no space or no internet is said plainly | desktop | SANDBOX ONLY |
| SG3 | A song | Choose an mp3 with tags, check the name, press Learn it | The page says how long it takes: about 10 minutes on a card, from half an hour to a couple of hours on the processor. Name and artist are filled in; the song shows in the list with percent and minutes left, then becomes a song she sings; she says it is ready | desktop, phone | test song only |
| SG4 | A bad file | Choose a text file, a 10 s sound, a 9 minute one | Each is refused in plain words, nothing is queued | desktop | safe |
| SG5 | A restart | Restart Core at about half a song | The song goes on from the last finished step and is done | desktop | SANDBOX ONLY |
| SG6 | The cross | Press the cross on a song being learned | The row goes, the program stops, the processor is free | desktop | test song only |
| SG7 | Talking meanwhile | Talk to her while a song is being learned | She answers as fast as before (within half a second) | voice | safe (remember=0) |
| SG8 | «Выучи песню …» | Ask by voice for a song she does not know | She offers to learn it from your file and never says she will look for it | voice | safe (remember=0) |
| SG9 | At night | Settings: At night; add a song by day | It waits for its turn until 1:00 | desktop | SANDBOX ONLY |
| SG10 | Remove the models | Settings, Remove the models, Yes | The disk is freed, songs stay, the page offers the download again | desktop | SANDBOX ONLY |
| SG11 | Languages | uk, ru, es, ja | Every text is translated and formal | phone | safe |
| SG12 | «Спой …» she lacks | Ask to sing a song she does not know, then one she knows, then «хватит» | The first: she says so and offers to learn it, no made-up lyrics. The second starts when she stops talking. The third stops it | voice, app | safe (remember=0) |
| SG13 | «Да, выучи» | Agree to SG12's offer in the app; the same in Discord | In the app the page opens and the button that chooses the file is lit (the download of the models before they are there). In Discord she tells the way in words | phone, desktop, Discord | safe (remember=0) |
| SG14 | A file in the chat | On the main screen press +, choose a song with «выучи» typed; again with nothing typed | With the word it is in the queue at once, name and artist from the file; without it she asks first whether to learn it. A file nobody answered about is gone from the disk after an hour or so | desktop, phone | test song only |
| SG15 | Remove the plugin | Plugins, Singing, Remove: read what goes; leave «Keep what is mine» on; install again. Then remove with it off | The size of the models is shown and freed, the data folder is gone, the songs are back after the install. With it off the songs go too | desktop | SANDBOX ONLY |
| SG16 | On the processor, on Windows with an NVIDIA card | Settings: Processor; learn a song | It is learned: the card is not hidden from PyTorch, whose Windows build crashes then (home PC 2026-12-26). Whatever ends the program early is named with its exit code on the page and in the log; there «Try again» goes on from the last finished step and «Remove» takes it away | desktop (Windows) | SANDBOX ONLY |
| SG17 | «Спой» and «хватит петь» | Say «спой» ten times over a day, stopping each song with «хватит петь» | She never asks which song: one starts, after one line of hers and not under it. The song stops each time | voice, app | safe (remember=0) |
| SG18 | The second step of the install | Install the plugin with no models on the disk; read the window; Later; open it again from the plugin's card; choose a disk, Download; then remove the plugin | The window opens by itself, names the size, the room needed and the disks; nothing is downloaded unasked; Later leaves the button on the card; the models lie on the chosen disk and go with the plugin | desktop, phone | SANDBOX ONLY |
| SG19 | The first minutes of the models' download | Press Download with no models on the disk and watch the window until it ends (NVIDIA card on Windows: the first step alone is about 4.5 GB) | The bar and the percent move within the first minute and never go back; the window and the plugin's card name the step: «Step 1 of 2» the programs, «Step 2 of 2» the models. Before 1.1.1 it said «Getting ready…» at zero for minutes | desktop, phone | SANDBOX ONLY |
| SG20 | Stop in the second step, then Download again | During «Step 2 of 2» press Stop, then Download on the same disk | It goes on in step 2 at about the same percent; the programs (PyTorch, 2.4 GB) are not downloaded again (home PC 2026-12-26: they were, and the bar stood near zero for 4 minutes) | desktop | SANDBOX ONLY |
| SG21 | How long a song takes | On the processor: read the page before any song was learned; learn one to the end; choose another file | First «from half an hour to a couple of hours»; after the first song the page names minutes for the chosen one, by this computer's own pace, and she says the same. A song of 2:19 took over an hour and a half on a Ryzen 5 1600, not «half an hour» | desktop | SANDBOX ONLY |
