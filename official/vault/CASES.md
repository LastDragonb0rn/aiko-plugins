# vault: regression cases

Run by a person or by Claude as a tester before every release, **with made-up secrets on a test Core only**: a tester never opens,
asks for or lists the owner's own secrets. Every bug found becomes a new row and, where code can check it, a failing test first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| VA1 | The first code | Open the vault, make up a code: 123456, then a good one typed twice | The simple one is refused; with the good one a secret can be added | PC, phone | SANDBOX ONLY |
| VA2 | Ask for a secret | Add «door code» with a made-up value; ask Aiko for it, type the code | The value is on the screen for 30 seconds. Aiko does not say it, and it is in no log and in no chat | PC, phone | SANDBOX ONLY |
| VA3 | Ask to hear it | «Say the door code aloud», type the code | She says it once; the switch in the window keeps it to the screen | PC, phone | SANDBOX ONLY |
| VA4 | Wrong codes | Type five wrong codes, restart Core, look again; then wait and type the right one | Locked for a minute, also after the restart; the page says how many wrong codes there were and when | PC, phone | SANDBOX ONLY |
| VA5 | A second device | Open the vault on another device, ask to be let in, allow it on the first with the code | Until then the second one opens nothing, and its page says to keep it open; after it the same code opens the vault there | PC and phone | SANDBOX ONLY |
| VA6 | Change the code | Change it on one device, then open the vault on the other | The old code opens nothing; the other device has to ask to be let in again | PC and phone | SANDBOX ONLY |
| VA7 | A face or a finger | Turn it on, ask for a secret; then add another finger to the phone and ask again | The first time no code is asked for; after the change the code is | phone, Mac | SANDBOX ONLY |
| VA8 | A new version | Press «Update», open the vault, type a wrong code, then the right one | The page names the version, the one installed now, the commit and the SHA-256; nothing is installed before the right code; the secrets are there afterwards | PC, phone | SANDBOX ONLY |
| VA9 | Taken away and back | Remove the plugin, install it again, type the code | The secrets are there, locked by the same code | PC | SANDBOX ONLY |
| VA10 | The open code is what runs | `python official/vault/check.py`; then change one letter in the installed page and run it again | «All files are the same»; then the file is named, and Aiko does not start the changed vault | PC | safe |
| VA11 | First the code, then the secret | Ask Aiko for a secret; look at the window before typing, after a wrong code and after the right one. Ask again and cancel | Before the right code there is only the question for the code: no window with the secret behind it, and nothing of its value. The secret comes in its place after the right code. Cancelled, the window closes | PC, phone | SANDBOX ONLY |
| VA12 | Straight to the clipboard | Turn on «Copy a secret to the clipboard at once», ask for a secret, type a wrong code, then the right one; paste it somewhere; look at the clipboard's history (Win+V); wait a minute and paste again. Then copy a word of your own within the minute. Turn the switch off and ask again | Nothing is copied before the right code. Then the page says it is copied, it pastes, and it is not in the history; after a minute there is nothing to paste. Your own word stays (on Android it goes too). With the switch off the clipboard is not touched | PC, phone | SANDBOX ONLY |
