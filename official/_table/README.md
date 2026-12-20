# Shared page code for games with friends and companions

Not a plugin: the pages of `cards`, `battleship` and the other table games
import these files at build time (each page's `build.mjs` bundles them in).
They speak the protocol of `aiko.sdk.TableGame` (SDK 1.21):

- `seats.ts`: the state a table answers with, seats around the person,
  whose move it is, and the news a friend's companion hears at home;
- `client.ts`: talking to the table (calls, the 1 s poll), the lobby (name,
  «With my companion», Sit down / Start / Get up) and, at a friend's table,
  the friend's companion played from their own Core (`aiko.home`);
- `words.ts`: the lobby's words in en/uk/ru and `makeText` for a page's own;
- `figures.ts`: the little players (the chess board's) for people and
  companions.
- `view.ts`: the «2D / 3D» switch (flat on a phone held upright, 3D on a
  tablet or a PC, kept per device as `aiko.<game>.view`) and the thin
  «who is winning» bar (roadmap 6.5.7): Battleship, then checkers, reversi,
  chess, backgammon, dominoes and the cards. `drawLead(..., lowerWins)` is
  for numbers where less is better (pips to go, tiles or cards left).

Every call to the table is waited on for at most `CALL_LIMIT_MS` (15 s;
her move from this device's Core `HOME_LIMIT_MS`, 60 s), and each page runs
its frames through the chess board's `everyFrame` (`chess/page/loop.ts`), so
neither a call that never answers nor one frame that throws stops the table
(aisuka M198 and the case for the table games).

Tests: `node --experimental-strip-types --test test/*.test.ts` from a page
folder with `npm test` (each page's test script includes `../../_table/test`).
