// Bug (aisuka M197): the board's frame loop asked for the next frame at the
// end of the frame, so one frame that threw stopped it for good, and every
// move waited for frames that never came. Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { everyFrame } from '../loop.ts';

test('a frame that throws does not stop the loop', () => {
  const queue: (() => void)[] = [];
  const errors: unknown[] = [];
  let frames = 0;
  everyFrame(
    () => {
      frames += 1;
      if (frames <= 2) throw new Error('shader not ready');
    },
    (frame) => queue.push(frame),
    (error) => errors.push(error)
  );
  for (let i = 0; i < 4; i += 1) queue.shift()!();

  assert.equal(frames, 5);
  assert.equal(queue.length, 1, 'the next frame is still asked for');
  assert.equal(errors.length, 1, 'reported once, not every frame');
});
