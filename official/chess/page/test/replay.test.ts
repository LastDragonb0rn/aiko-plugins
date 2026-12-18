// Bug (NZ, 2026-12-12): when she took his piece, her player never walked
// over: the capture just appeared. Her reply came back (by the 1.5 s poll)
// while his own move was still being carried; the board was then set from
// that newer state, so her piece had already moved and her move had nothing
// left to animate. Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Replay, type ReplayState } from '../replay.ts';

const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));

function game(moves: string[], squares: string): ReplayState<string> {
  return { moves, squares: [squares], fresh: false };
}

test('her capture that arrives during my move is still walked, not skipped', async () => {
  const shown: string[] = [];
  const boards: string[] = [];
  const replay = new Replay<string>({
    animate: async (move) => {
      shown.push(move);
      await wait(20);
    },
    setBoard: (squares) => boards.push(squares[0]),
  });
  replay.reset(game([], 'start'));

  const mine = replay.apply(game(['e2e4'], 'after e4'));
  await wait(5); // my piece is still being carried...
  void replay.apply(game(['e2e4', 'd5e4'], 'after dxe4')); // ...when her capture comes in
  await mine;
  await replay.idle();

  assert.deepEqual(shown, ['e2e4', 'd5e4']);
  // The board is set only from the state that matches what was shown.
  assert.deepEqual(boards, ['start', 'after dxe4']);
  assert.equal(replay.shown, 2);
});

test('an older answer arriving late does not wind the board back', async () => {
  const boards: string[] = [];
  const replay = new Replay<string>({ animate: async () => undefined, setBoard: (s) => boards.push(s[0]) });
  replay.reset(game([], 'start'));
  const early = replay.ticket(); // a poll sent before my move
  const late = replay.ticket(); // the move's own answer
  await replay.apply(game(['e2e4', 'e7e5'], 'after e5'), late);
  await replay.apply(game([], 'start'), early);

  assert.equal(replay.shown, 2);
  assert.deepEqual(boards, ['start', 'after e5']);
});

test('a new game resets the board at once', async () => {
  const boards: string[] = [];
  const replay = new Replay<string>({ animate: async () => undefined, setBoard: (s) => boards.push(s[0]) });
  replay.reset(game([], 'start'));
  await replay.apply(game(['e2e4'], 'after e4'));
  await replay.apply({ moves: [], squares: ['new'], fresh: true });

  assert.equal(replay.shown, 0);
  assert.deepEqual(boards, ['start', 'after e4', 'new']);
});

// Bug (aisuka M198, 2026-12-18): on the first open of Apps -> Chess on the
// emulator, taps reached the board but no move was sent for minutes; "New
// game" and turning animations off did nothing, reopening fixed it. A move's
// animation that never settled (a walk waiting for frames that did not come)
// kept the queue busy, and a busy board ignores every tap.
test('a move whose animation never settles does not hold the board', async () => {
  const boards: string[] = [];
  const cut: string[] = [];
  const replay = new Replay<string>({
    animate: () => new Promise<void>(() => undefined),
    setBoard: (s) => boards.push(s[0]),
    limitMs: 30,
    cutShort: (move) => cut.push(move),
  });
  replay.reset(game([], 'start'));
  void replay.apply(game(['e2e4', 'e7e5'], 'after e5'));
  assert.equal(replay.busy, true);
  await wait(150);

  assert.equal(replay.busy, false, 'the board takes taps again');
  assert.deepEqual(cut, ['e2e4'], 'the rest is set at once, not animated');
  assert.equal(replay.shown, 2);
  assert.deepEqual(boards, ['start', 'after e5']);
});

test('an animation that fails still lets the board go on', async () => {
  const boards: string[] = [];
  const replay = new Replay<string>({
    animate: async () => {
      throw new Error('no frame');
    },
    setBoard: (s) => boards.push(s[0]),
    limitMs: 1000,
  });
  replay.reset(game([], 'start'));
  await replay.apply(game(['e2e4'], 'after e4'));

  assert.equal(replay.busy, false);
  assert.deepEqual(boards, ['start', 'after e4']);
});
