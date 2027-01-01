# runpod: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). A real computer costs money: a row marked PAID is
run only with the owner's yes for that run, about $0.25-0.30 an hour. Every bug
found becomes a new row and, where code can check it, a failing test in `tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| RP1 | The key | Apps → «Rented graphics card» without a key; paste a wrong one, then a right one; then «Remove the key» | Three steps with links; «Runpod did not accept the key»; then the sets. The key is never shown, and is not in the plugin's folder | desktop | OWNER (his account) |
| RP2 | It cannot start | Turn on with no money, with a key Runpod no longer takes, with no free card, with the network off | Each time its own sentence and «It did not start»; nothing is rented | desktop | sandbox only |
| RP3 | On and off | Choose «Quick start», press «Turn on» twice, talk, press «Turn off» | The price is said before the second press; while it starts she speaks from home; then hearing and voice come from the rented computer, without a new conversation; after «Turn off» from home again, and the computer is gone at Runpod | desktop | PAID |
| RP4 | The language decides | Speech language Russian, then Ukrainian, English, Spanish, Japanese | Only models that know the language are offered, by their real names beside the ones at home; the Russian voices only for Russian | desktop, mobile | safe |
| RP5 | The language changes while it is on | Turn on a Russian set, then switch the speech language to Ukrainian | Within seconds she is home again, the card is turned off, the page says why and offers a new set | desktop | PAID |
| RP6 | It turns itself off | Stop talking; or talk past the longest time | Off after the minutes chosen without a talk, and at the limit even in the middle of a talk; she goes on from home | desktop | PAID |
| RP7 | Nothing is left behind | Turn off while Runpod does not answer; restart Aiko while it is on; stop Aiko for 30 minutes while it is on | «Turning off…» until Runpod agrees; the same computer is found again; the computer ends itself | desktop | PAID |
| RP8 | It fails on the way | The computer does not come up, or falls silent | She is home at once, the computer is given back, the page says so | desktop | sandbox only |
| RP9 | By itself when I come | Switch it on, come to talk; the same in quiet hours and with the switch off | It starts only with the switch on and outside quiet hours; after a failed start not again for 15 minutes | desktop, mobile | PAID |
| RP10 | What goes there | Read `server/runpod_cloud/rent.py` and a request in the tests | The open server and pinned package names; no code of Aiko's, no key, no memory. Her voice clips go only for the cloned voice | none | safe |
| RP11 | Every language | Switch the app to uk, ru, es, ja; both widths, five themes | All words in that language, formal address, nothing cut off, no sideways scroll | desktop, mobile | safe |
