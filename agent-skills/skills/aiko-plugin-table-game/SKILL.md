---
name: aiko-plugin-table-game
description: Make a board, card or tile game for Aiko on the SDK's TableGame, where she chooses her own moves and friends can sit down. Use for any Aiko plugin that is a turn-based game with a page; not for voice-only games like a quiz.
---

# A table game on `TableGame`

## Where the files are

Paths here are in the public repository `LastDragonb0rn/aiko-plugins`. Read them
in a checkout beside the plugin, never from memory: the SDK grows every week.
None there yet?

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
```
Read first, in this order:

1. `sdk/src/aiko/sdk/table_game.py`: the docstring at the top is the whole
   page protocol, and the methods under "the rules" are what you write;
2. `examples/tic-tac-toe`: a whole small game, with the rules (`board.py`), the
   stand-in player (`bot.py`), the `TableGame` (`__init__.py`) and a page of one
   HTML file;
3. `official/reversi` when yours is bigger: a game of the store, for up to four
   players in two sides;
4. `sdk/src/aiko/sdk/table.py` when the game has sides or friends.

## Steps

1. **The rules in a class of their own**, with no SDK in it: start, whose turn,
   legal moves, make a move (raise `ValueError` on a wrong one), who won. Test
   these first.
2. **Subclass `TableGame`** and fill in `new_game`, `waiting`, `legal`, `play`,
   `view`, `finished`, `bot_move` and `outcome`.
3. **Make her moves readable.** `label` names a move for her model in the same
   words the page shows ("B2", not `[1, 1]`), and `rules_hint` says in two or
   three sentences how to read the view and what wins. By default she is shown
   the view as raw JSON: write `position` when a board in plain marks reads
   better. Check that
   `options(seat, legal)` lists every move; for shapes the default cannot read
   it gives an empty list, and then only the stand-in plays.
4. **Say who did what so that she cannot mix it up.** In what a tool returns
   and in `news`, her side is "I" and everybody else goes by name ("I won with
   A1, B1, C1", "Kim lost"), never "you won": she is speaking to a person, and
   takes "you" for them. `situation` in the example does it.
5. **Hidden cards stay hidden.** `view(mine)` shows only what the seats in
   `mine` may see. Set `open_information = True` only when everybody sees
   everything: she says her plan aloud then.
6. **The page**: `ctx.add_app(..., guests=True)` with the game's `call` as its
   `call`. A small game is one HTML file with no build, as in the example: ask
   `state` once a second, draw it, and send `sit`, `start`, `act`. Show `error`,
   whose move it is, and `engine_moved`. A `sit` at a full table gives no error:
   look whether the caller is among `seats`. The bigger official pages share `official/_table`; outside this repository copy what you need
   (MIT), do not import it.
   `guests=True` lets friends open the page too. Leave it out for a game with
   her alone. With it, `aiko.table.guest` says that the page is at a friend's:
   either let the friend sit without a companion, as the example does, or
   relay `hello`, `decide` and `news` to `aiko.home`.
7. **Register a `Sensor` whose `run` waits for ever** (`BoardWatch` in
   reversi). Without one she never hears about the game.
8. **Permissions**: `brain = ["play"]` so that she chooses her moves, and
   `memory = ["games"]` when `outcome` should count for the ratings.

## Test it without Aiko

With no `ctx` the stand-in moves at once, so a whole game runs in a test:

```python
me = {"from": {"id": "owner"}}
game = MyGame()
asyncio.run(game.call({"op": "sit", "companion": True, **me}))
asyncio.run(game.call({"op": "start", **me}))
```

Play to the end through `call` with `act` and the first move in
`state["legal"]`. Test also: a wrong move gives `error` and changes nothing,
and `view` of one seat does not hold another's hidden part. Then pass any small
object as `ctx`, with an async `choose_move` that returns one of the moves it
was offered (`Brain` in the example's tests). Her moves run in the background
then: `await game.settled()` before you look.

## Done when

A whole game runs in the tests both ways (the stand-in, and `choose_move`),
and the page plays one against the real `call` in a browser.
