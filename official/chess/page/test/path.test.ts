// NZ, 2026-12-12: the little players walked straight through the pieces.
// NZ, 2026-12-18 (chess 1.4.5, aisuka case M169): then they always went the
// long way round along the edges of the squares, even a pawn carried one
// square forward with nothing in the way. Straight when the way is free,
// round only the pieces really in it.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CLEAR, distanceToLeg, route } from '../path.ts';
import type { Point } from '../path.ts';

const TILE = 1.35;
const HALF = TILE * 4;
const RADIUS = CLEAR * TILE;
const centre = (file: number, rank: number) => ({ x: (file - 3.5) * TILE, z: (3.5 - rank) * TILE });
const at = (square: string) => centre(square.charCodeAt(0) - 97, Number(square[1]) - 1);
/** Where white's player stands to reach a square: on its edge toward white's side. */
const standBy = (square: string) => ({ x: at(square).x, z: at(square).z + TILE / 2 });
const pieces = (...squares: string[]) => squares.map(at);
const length = (points: Point[]) =>
  points.slice(1).reduce((sum, p, i) => sum + Math.hypot(p.x - points[i].x, p.z - points[i].z), 0);

/** The starting position, less the squares given. */
function start(...without: string[]): Point[] {
  const squares: string[] = [];
  for (const file of 'abcdefgh') for (const rank of [1, 2, 7, 8]) squares.push(`${file}${rank}`);
  return pieces(...squares.filter((s) => !without.includes(s)));
}

function assertClear(points: Point[], obstacles: Point[], from: Point, to: Point): void {
  assert.deepEqual(points[0], from);
  assert.deepEqual(points.at(-1), to);
  for (let i = 1; i < points.length; i += 1) {
    for (const o of obstacles) {
      // A piece the walker stands at (to lift or push it) is kept at that distance.
      const r = Math.min(RADIUS, Math.hypot(o.x - from.x, o.z - from.z), Math.hypot(o.x - to.x, o.z - to.z));
      assert.ok(
        distanceToLeg(points[i - 1], points[i], o) >= r - 1e-9,
        `leg ${i} passes through the piece at ${o.x.toFixed(2)},${o.z.toFixed(2)}`,
      );
    }
  }
}

test('a pawn carried one square forward goes straight, with no detour', () => {
  // e2-e3: the pawn is in the hands, e2 is empty, nothing stands on e3.
  const from = standBy('e2');
  const to = standBy('e3');
  assert.deepEqual(route(from, to, TILE, HALF, start('e2')), [from, to]);
});

test('a free diagonal is one straight leg too', () => {
  const from = standBy('c1');
  const to = standBy('g5');
  assert.deepEqual(route(from, to, TILE, HALF, pieces('a8', 'h1')), [from, to]);
});

test('with an empty board every walk is one straight leg', () => {
  const home = { x: -1.6, z: HALF + 1.2 };
  for (const square of ['a1', 'd4', 'h8', 'f6']) assert.deepEqual(route(home, standBy(square), TILE, HALF), [home, standBy(square)]);
});

test('a piece in the way is walked round, by the corners of its square', () => {
  // e2-e4 with a piece on e3: the straight line goes through it.
  const from = standBy('e2');
  const to = standBy('e4');
  const obstacles = pieces('e3');
  const points = route(from, to, TILE, HALF, obstacles);
  assert.ok(points.length > 2, 'not straight through e3');
  assertClear(points, obstacles, from, to);
  // Round the one piece, not along the edges of every square on the way.
  assert.ok(points.length <= 4, `${points.length - 2} turns`);
  assert.ok(length(points) < 2 * TILE + TILE, `walked ${length(points).toFixed(2)}`);
});

test('from home onto a crowded board, no leg crosses a piece', () => {
  const home = { x: -1.6, z: HALF + 1.2 };
  const obstacles = start();
  for (const square of ['e2', 'd1', 'b2', 'h2']) {
    const to = standBy(square);
    assertClear(route(home, to, TILE, HALF, obstacles), obstacles, home, to);
  }
  // Every square taken: still clear, still there.
  const full: Point[] = [];
  for (let file = 0; file < 8; file += 1) for (let rank = 0; rank < 8; rank += 1) full.push(centre(file, rank));
  const to = { x: at('f6').x, z: at('f6').z + TILE / 2 };
  assertClear(route(home, to, TILE, HALF, full), full, home, to);
});

test('a knight is carried round the pawns, not through them', () => {
  // Ng1-f3 from the start: the knight is in the hands, the g2 and f2 pawns stand between.
  const from = standBy('g1');
  const to = standBy('f3');
  const obstacles = start('g1');
  const points = route(from, to, TILE, HALF, obstacles);
  assertClear(points, obstacles, from, to);
  assert.ok(points.length <= 5, `${points.length - 2} turns`);
  // A sensible way round: no longer than going along the edges.
  assert.ok(length(points) <= 4 * TILE, `walked ${length(points).toFixed(2)}`);
  // Later, with the f2 pawn gone, the line past g2 is free: straight.
  const later = route(standBy('g1'), standBy('f3'), TILE, HALF, start('g1', 'f2'));
  assert.ok(later.length <= 3, `${later.length - 2} turns with f2 empty`);
});

test('a walk cut short halfway carries on from where the player stands', () => {
  const from = { x: TILE, z: 0.4 };
  const to = standBy('g3');
  const obstacles = pieces('f3', 'g4');
  const points = route(from, to, TILE, HALF, obstacles);
  assertClear(points, obstacles, from, to);
});

test('standing at the piece it lifts is not counted as in the way', () => {
  // The player steps up to e2 to lift the pawn: e2's own piece holds the target.
  const from = { x: -1.6, z: HALF + 1.2 };
  const pawn = at('e2');
  const to = { x: pawn.x, z: pawn.z + 0.3 };
  assert.deepEqual(route(from, to, TILE, HALF, [pawn]), [from, to]);
});

test('a pusher standing close behind its piece walks round it, not through it', () => {
  // Checkers: after pushing a piece to d4, the player stands close behind it
  // and must get to the corner on its other side for the next push.
  const piece = at('d4');
  const from = { x: piece.x - 0.4, z: piece.z + 0.4 };
  const to = { x: piece.x + TILE / 2, z: piece.z - TILE / 2 };
  const points = route(from, to, TILE, HALF, [piece]);
  assert.ok(points.length > 2, 'not straight through the piece');
  assertClear(points, [piece], from, to);
});
