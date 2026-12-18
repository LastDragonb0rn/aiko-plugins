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

Tests: `node --experimental-strip-types --test test/*.test.ts` from a page
folder with `npm test` (each page's test script includes `../../_table/test`).
