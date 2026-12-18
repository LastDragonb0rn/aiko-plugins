// The board's frame loop. Every walk, carry and glide on the board moves
// with the frames, so a frame that throws must not stop the loop: once it
// stopped, every move waited for frames that never came and the board took
// no taps (aisuka M197). Kept free of three.js so it can be tested on its own.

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
