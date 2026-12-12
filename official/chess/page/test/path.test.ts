// NZ, 2026-12-12: the little players walked straight through the pieces.
// They now keep to the lines between the squares, where no piece stands.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { route } from '../path.ts';

const TILE = 1.35;
const HALF = TILE * 4;
const centre = (file: number, rank: number) => ({ x: (file - 3.5) * TILE, z: (3.5 - rank) * TILE });
const onLine = (v: number) => Math.abs(v / TILE - Math.round(v / TILE)) < 1e-9;

/** How close a straight leg comes to a square's centre. */
function closest(a: { x: number; z: number }, b: { x: number; z: number }, p: { x: number; z: number }): number {
  const dx = b.x - a.x;
  const dz = b.z - a.z;
  const len = dx * dx + dz * dz;
  const t = len ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.z - a.z) * dz) / len)) : 0;
  return Math.hypot(a.x + t * dx - p.x, a.z + t * dz - p.z);
}

test('from home to a square on the far side, no leg crosses a square', () => {
  const home = { x: -1.6, z: HALF + 1.2 };
  const target = { x: centre(5, 5).x, z: centre(5, 5).z + TILE / 2 }; // in front of f6
  const points = route(home, target, TILE, HALF);
  assert.deepEqual(points.at(-1), target);
  for (let i = 1; i < points.length; i += 1) {
    for (let file = 0; file < 8; file += 1) {
      for (let rank = 0; rank < 8; rank += 1) {
        assert.ok(
          closest(points[i - 1], points[i], centre(file, rank)) >= TILE / 2 - 1e-9,
          `leg ${i} passes through the piece on ${'abcdefgh'[file]}${rank + 1}`,
        );
      }
    }
  }
});

test('every turn is on a line between squares', () => {
  const points = route({ x: centre(1, 0).x, z: centre(1, 0).z - TILE / 2 }, { x: centre(6, 7).x, z: centre(6, 7).z + TILE / 2 }, TILE, HALF);
  for (const p of points.slice(1, -1)) assert.ok(onLine(p.x) && onLine(p.z), `turn at ${p.x},${p.z}`);
});

test('a step along one line is a single leg', () => {
  const from = { x: centre(2, 3).x, z: centre(2, 3).z + TILE / 2 };
  const to = { x: centre(5, 3).x, z: from.z };
  assert.deepEqual(route(from, to, TILE, HALF), [from, to]);
});

test('a walk cut short halfway along a lane carries on along it', () => {
  const from = { x: TILE, z: 0.4 };
  const to = { x: centre(6, 2).x, z: centre(6, 2).z + TILE / 2 };
  assert.deepEqual(route(from, to, TILE, HALF), [from, { x: TILE, z: to.z }, to]);
});
