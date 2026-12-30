# vault-trial: cases

Only with made-up values. SANDBOX ONLY: a test Core, never the owner's real one. The trial
does not touch the real vault, its store entries or the devices let into it.

Checked in the cloud on 2026-12-30: VT1-VT5 with a real Core on Linux and the app's own build in
Chromium 159 (PC and phone size); the page alone in WebKitGTK 2.52 under a `tauri://` address (VT1, VT2, VT4, VT5).
Not checked yet: Windows, Android, iOS, macOS.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| VT1 | It connects | Import the package, turn it on, open Apps → Vault trial | «Connected. Core carries only sealed messages.» | each system | SANDBOX ONLY |
| VT2 | Lock and open | Code 271828, value canary-Zq7-4821, «Lock the value»; type the code again, «Open it» | The value is shown | each system | SANDBOX ONLY |
| VT3 | After reopening | Lock, leave the page, open it again; a wrong code, then the right one | «Wrong code. Tries left: 4.», then the value: the masked bytes were kept | each system | SANDBOX ONLY |
| VT4 | What the page can | Read «This page can» | secure context, system cryptography, code mask: yes (note the ms); the four others: no | each system | SANDBOX ONLY |
| VT5 | What the process may | Read «The vault's process» | own process: yes; network, Aiko files, programs, native libraries: refused; through cffi: allowed (known, to be closed in Core); keys in environment: none. Note the key store's name | Core's system | SANDBOX ONLY |
| VT6 | Nothing left behind | After VT2 look for the code and the value in the test Core's folder and log | Found nowhere | Core's system | SANDBOX ONLY |
