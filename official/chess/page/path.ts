// The way a little player walks across the board: along the lines between
// the squares, where no piece ever stands, instead of straight through the
// pieces. Plain numbers, no three.js, so it can be tested on its own.

export interface Point {
  x: number;
  z: number;
}

const near = (a: number, b: number) => Math.abs(a - b) < 1e-6;
const lineOf = (v: number, tile: number, half: number) =>
  Math.max(-half, Math.min(half, Math.round(v / tile) * tile));

/**
 * Corner points from `from` to `to`, both standing on a line between squares
 * (a player's home beside the board, or the edge of a square it reaches
 * over). The path goes sideways along `from`'s line to the nearest crossing,
 * along the board to `to`'s line, then sideways to `to`.
 */
export function route(from: Point, to: Point, tile: number, half: number): Point[] {
  const points: Point[] = [from];
  const add = (p: Point) => {
    const last = points[points.length - 1];
    if (!near(last.x, p.x) || !near(last.z, p.z)) points.push(p);
  };
  if (near(from.z, to.z)) {
    add(to);
    return points;
  }
  // Stopped halfway along a lane (a walk home cut short): carry on along it.
  if (near(from.x, lineOf(from.x, tile, half)) && !near(from.z, lineOf(from.z, tile, half))) {
    add({ x: from.x, z: to.z });
    add(to);
    return points;
  }
  // The lane running the length of the board, nearest to both ends.
  const lane = lineOf((from.x + to.x) / 2, tile, half);
  add({ x: lane, z: from.z });
  add({ x: lane, z: to.z });
  add(to);
  return points;
}
