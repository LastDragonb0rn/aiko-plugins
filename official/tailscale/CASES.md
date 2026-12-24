# tailscale: regression cases

Run by a person or by Claude as a tester before every plugin release and in every
full regression (roadmap 6.5.8). Tailscale is never installed or signed in on the
owner's home PC by a tester: that is the owner's own account (rows marked OWNER).
Every bug found becomes a new row and, where code can check it, a failing test in
`tests/` first.

| ID | Case | Do | Must happen | Devices | On the real Core |
|---|---|---|---|---|---|
| TS1 | A third party, said before the install | Apps → «Away from home» in the desktop app on a test Windows profile without Tailscale | The note says Tailscale is Tailscale Inc.'s service, not Aiko's, with «Terms of Service» and «Privacy policy» opening in the browser; «Install Tailscale» stays disabled until «I understand» is ticked | desktop | sandbox only |
| TS2 | Step-by-step guide | Same page, then on the Android emulator | Five steps: account (opens the sign-up page), install on the home computer, sign in there, the phone app (opens the download page), sign in on the phone; steps already done are ticked | desktop, mobile | safe (read only) |
| TS3 | Install and sign-in only at the home computer | Open it on the phone; then on the test Windows profile press Install, then Sign in | The phone shows the state and «Installing and signing in happen in the Aiko app on the home computer.», no buttons; on the PC winget installs (the administrator's yes), then the sign-in page opens once and the state turns «Tailscale is on … as <name>» | desktop, mobile | OWNER (his account) |
| TS4 | Every language | Switch the app to uk, ru, es, ja | All words in that language, formal address, nothing about the person in one gender | desktop | safe |
