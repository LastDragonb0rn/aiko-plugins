// The way a little player walks across the board: straight to where it is
// going when no piece stands in the way, and round the pieces that do, by
// the corners of their squares, never through a piece. Plain numbers, no
// three.js, so it can be tested on its own (the checkers board uses it too).

export interface Point {
  x: number;
  z: number;
}

/** Something on the board to walk round: a piece, by its centre. */
export interface Obstacle extends Point {
  /** How close the walker's centre may come; the route's `clear` when left out. */
  r?: number;
}

/** How close a walker's centre may come to a piece's: its foot plus half a walker. */
export const CLEAR = 0.47;

const EPS = 1e-9;
const near = (a: Point, b: Point) => Math.abs(a.x - b.x) < 1e-6 && Math.abs(a.z - b.z) < 1e-6;

/** How close the straight leg from `a` to `b` comes to `p`. */
export function distanceToLeg(a: Point, b: Point, p: Point): number {
  const dx = b.x - a.x;
  const dz = b.z - a.z;
  const len = dx * dx + dz * dz;
  const t = len ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.z - a.z) * dz) / len)) : 0;
  return Math.hypot(a.x + t * dx - p.x, a.z + t * dz - p.z);
}

/**
 * Corner points from `from` to `to`, both ends included.
 *
 * A straight line when it passes clear of every obstacle: a pawn one square
 * forward is carried straight there. When pieces are in the way, the
 * shortest way round them that turns only at the corners of squares (the
 * crossings of the lines between them, where no piece ever stands, also one
 * square beyond the board for the walk from home). A walker that starts or
 * ends closer to a piece than `clear` (standing at it to lift or push it)
 * keeps that distance from it, so it steps away from the piece, never
 * through it.
 *
 * @param tile The side of a square.
 * @param half Half the board's width: the board runs from -half to half.
 * @param obstacles The pieces standing on the board (and beside it).
 * @param clear How close the walker may come to an obstacle, in squares.
 */
export function route(
  from: Point,
  to: Point,
  tile: number,
  half: number,
  obstacles: Obstacle[] = [],
  clear = CLEAR,
): Point[] {
  if (near(from, to)) return [from];
  // A walker already standing closer to a piece (to lift it, or pushing it)
  // keeps no more than that distance from it: it may step away, never through.
  const away = (p: Point, o: Point) => Math.hypot(p.x - o.x, p.z - o.z);
  const blocking = obstacles.map((o) => ({ x: o.x, z: o.z, r: Math.min(o.r ?? clear * tile, away(from, o), away(to, o)) }));
  const inside = (p: Point, o: Required<Obstacle>) => away(p, o) < o.r - EPS;
  const free = (a: Point, b: Point) => blocking.every((o) => distanceToLeg(a, b, o) >= o.r - EPS);
  if (free(from, to)) return [from, to];

  // The corners of the squares, one ring beyond the board too.
  const lines = Math.round(half / tile) + 1;
  const nodes: Point[] = [from, to];
  for (let i = -lines; i <= lines; i += 1) {
    for (let j = -lines; j <= lines; j += 1) {
      const p = { x: i * tile, z: j * tile };
      if (!blocking.some((o) => inside(p, o))) nodes.push(p);
    }
  }

  // Shortest path over the corners that see each other (Dijkstra; a little
  // extra per turn, so of two equal ways the straighter one wins).
  const TURN = tile * 0.05;
  const n = nodes.length;
  const cost = new Array<number>(n).fill(Infinity);
  const back = new Array<number>(n).fill(-1);
  const done = new Array<boolean>(n).fill(false);
  cost[0] = 0;
  for (;;) {
    let at = -1;
    for (let i = 0; i < n; i += 1) if (!done[i] && cost[i] < Infinity && (at < 0 || cost[i] < cost[at])) at = i;
    if (at < 0 || at === 1) break;
    done[at] = true;
    for (let i = 0; i < n; i += 1) {
      if (done[i]) continue;
      const step = Math.hypot(nodes[i].x - nodes[at].x, nodes[i].z - nodes[at].z) + TURN;
      if (cost[at] + step < cost[i] && free(nodes[at], nodes[i])) {
        cost[i] = cost[at] + step;
        back[i] = at;
      }
    }
  }
  if (back[1] < 0) return [from, to]; // Walled in: nothing better than straight.
  const points: Point[] = [];
  for (let i = 1; i >= 0; i = back[i]) {
    points.unshift(nodes[i]);
    if (i === 0) break;
  }
  return points;
}
