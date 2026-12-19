// The board's frame loop. Every walk, carry and glide on the board moves
// with the frames, so a frame that throws must not stop the loop: once it
// stopped, every move waited for frames that never came and the board took
// no taps (aisuka M198). Kept free of three.js so it can be tested on its own.
// Shared with checkers and the table games (official/_table).

/** Run `step` on every frame from now on, even after a frame that throws. */
export function everyFrame(
  step: () => void,
  next: (frame: () => void) => unknown = (frame) => requestAnimationFrame(frame),
  report: (error: unknown) => void = (error) => console.warn('A board frame failed; the next one goes on', error)
): void {
  let reported = false;
  const frame = () => {
    // The next frame is asked for first, so nothing in this one can cancel it.
    next(frame);
    try {
      step();
    } catch (error) {
      // Once: a frame that fails every time would flood the log.
      if (!reported) report(error);
      reported = true;
    }
  };
  frame();
}

/** A promise that took longer than its limit (`timeLimit`). */
export class TimedOut extends Error {}

/**
 * `promise`, but rejected with `TimedOut` once `ms` pass without an answer,
 * so whatever waits on it (a lock on taps, the poll) is never held for good.
 */
export function timeLimit<T>(promise: Promise<T>, ms: number): Promise<T> {
  return new Promise<T>((done, fail) => {
    const timer = setTimeout(() => fail(new TimedOut(`no answer in ${ms} ms`)), ms);
    promise.then(
      (value) => {
        clearTimeout(timer);
        done(value);
      },
      (error: unknown) => {
        clearTimeout(timer);
        fail(error);
      }
    );
  });
}
