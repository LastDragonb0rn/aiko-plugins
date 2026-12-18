// How a little player pushes a draughts piece: plain numbers, no three.js,
// so it can be tested on its own.
//
// A piece moves along a diagonal. The player stands behind it on that
// diagonal, at the corner of the square it leaves, which is a crossing of
// the lines between squares where no piece ever stands, and pushes it
// across like a sledge. A capture turns at every square it lands on; the
// player walks round the piece to its next corner and pushes again.

export interface Point {
  x: number;
  z: number;
}

/** `c3` -> 18 (a1 is 0, h8 is 63). */
export const squareOf = (name: string): number => name.charCodeAt(0) - 97 + (Number(name[1]) - 1) * 8;

/** The squares a move stands on, start to end: `c3-d4`, `c3:e5:g3`. */
export function pathOf(uci: string): number[] {
  return (uci.match(/[a-h][1-8]/g) ?? []).map(squareOf);
}

/** Where a square's middle is: a1 is 0, h8 is 63; white's side is +z. */
export function spot(square: number, tile: number): Point {
  return { x: ((square % 8) - 3.5) * tile, z: (3.5 - Math.floor(square / 8)) * tile };
}

/** One straight push, from one square to another along a diagonal. */
export interface Leg {
  from: number;
  to: number;
  /** Squares of taken pieces this push runs into, nearest first. */
  hits: number[];
}

/** The pushes of a move, and which taken piece each one knocks off the board. */
export function legsOf(path: number[], taken: number[]): Leg[] {
  const legs: Leg[] = [];
  for (let i = 1; i < path.length; i += 1) {
    const from = path[i - 1];
    const to = path[i];
    const df = Math.sign((to % 8) - (from % 8));
    const dr = Math.sign(Math.floor(to / 8) - Math.floor(from / 8));
    const hits: number[] = [];
    for (let sq = from + df + 8 * dr; sq !== to; sq += df + 8 * dr) {
      if (taken.includes(sq)) hits.push(sq);
    }
    legs.push({ from, to, hits });
  }
  return legs;
}

/**
 * Where the player stands to push a piece from `from` toward `to`: the corner
 * of `from`'s square straight behind it on the diagonal.
 */
export function behind(from: number, to: number, tile: number): Point {
  const a = spot(from, tile);
  const b = spot(to, tile);
  return { x: a.x - (Math.sign(b.x - a.x) * tile) / 2, z: a.z - (Math.sign(b.z - a.z) * tile) / 2 };
}

/**
 * How far along a push (0..1) the piece touches a piece it takes: when the
 * centres are `reach` apart.
 */
export function hitAt(from: number, to: number, hit: number, tile: number, reach: number): number {
  const a = spot(from, tile);
  const b = spot(to, tile);
  const h = spot(hit, tile);
  const length = Math.hypot(b.x - a.x, b.z - a.z);
  const along = Math.hypot(h.x - a.x, h.z - a.z) - reach;
  return Math.max(0, Math.min(1, along / length));
}

/**
 * A sledge's run: quick to get going, a long glide, a soft stop. Eases 0..1
 * to 0..1; the push starts a little faster than a plain smooth step.
 */
export function glide(t: number): number {
  const u = Math.min(1, Math.max(0, t));
  // Smoothstep blended with an ease-out, so the start has more push.
  const smooth = u * u * (3 - 2 * u);
  const out = 1 - Math.pow(1 - u, 2.4);
  return smooth * 0.45 + out * 0.55;
}

/** Pieces each side has lost: twelve less what is on the board. */
export function lostCounts(squares: string[]): { white: number; black: number } {
  let white = 12;
  let black = 12;
  for (const code of squares) {
    if (code === 'w' || code === 'W') white -= 1;
    else if (code === 'b' || code === 'B') black -= 1;
  }
  return { white: Math.max(0, white), black: Math.max(0, black) };
}
