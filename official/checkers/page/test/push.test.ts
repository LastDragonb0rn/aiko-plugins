// NZ, 2026-12-18: checkers like the chess board, but the little players push
// the pieces across like sledges instead of carrying them. Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { pathOf, legsOf, behind, hitAt, glide, lostCounts, spot, squareOf } from '../push.ts';

const TILE = 1.35;
const near = (a: number, b: number) => Math.abs(a - b) < 1e-9;

test('a move names the squares it stands on, steps and captures alike', () => {
  assert.deepEqual(pathOf('c3-d4'), [squareOf('c3'), squareOf('d4')]);
  assert.deepEqual(pathOf('c3:e5:g3'), [18, 36, 22]);
});

test('each push of a capture knocks off the piece on its own diagonal', () => {
  const legs = legsOf(pathOf('c3:e5:g3'), ['d4', 'f4'].map(squareOf));
  assert.deepEqual(legs, [
    { from: 18, to: 36, hits: [squareOf('d4')] },
    { from: 36, to: 22, hits: [squareOf('f4')] },
  ]);
  // A flying king: the piece it takes is far along the line.
  assert.deepEqual(legsOf(pathOf('a1:g7'), [squareOf('e5')])[0].hits, [squareOf('e5')]);
  assert.deepEqual(legsOf(pathOf('c3-d4'), [])[0].hits, []);
});

test('the pusher stands at the corner behind the piece, on the lines between squares', () => {
  for (const [from, to] of [['c3', 'd4'], ['c3', 'b4'], ['e5', 'c3'], ['h2', 'g1']]) {
    const p = behind(squareOf(from), squareOf(to), TILE);
    const a = spot(squareOf(from), TILE);
    const b = spot(squareOf(to), TILE);
    // On a crossing of the lines, where no piece ever stands...
    assert.ok(near(p.x / TILE, Math.round(p.x / TILE)) && near(p.z / TILE, Math.round(p.z / TILE)), `${from}${to}`);
    // ...on the far side of the piece from where it goes.
    assert.ok((p.x - a.x) * (b.x - a.x) < 0 && (p.z - a.z) * (b.z - a.z) < 0, `${from}${to}`);
  }
});

test('a taken piece is hit just before the pushed one reaches its square', () => {
  const at = hitAt(squareOf('c3'), squareOf('e5'), squareOf('d4'), TILE, 0.9);
  assert.ok(at > 0.1 && at < 0.5, String(at));
  assert.ok(hitAt(squareOf('a1'), squareOf('h8'), squareOf('e5'), TILE, 0.9) > at);
});

test('the slide starts with a shove and comes to a soft stop', () => {
  assert.equal(glide(0), 0);
  assert.equal(glide(1), 1);
  let last = 0;
  for (let t = 0.05; t <= 1; t += 0.05) {
    assert.ok(glide(t) >= last);
    last = glide(t);
  }
  assert.ok(glide(0.25) > 0.25 * 0.25 * (3 - 0.5), 'faster off the mark than a plain smooth step');
  assert.ok(glide(0.98) - glide(0.96) < 0.02, 'eases in to stop');
});

test('the trophies are the pieces each side has lost', () => {
  const squares = Array(64).fill('');
  squares[0] = 'w';
  squares[2] = 'W';
  squares[63] = 'b';
  assert.deepEqual(lostCounts(squares), { white: 10, black: 11 });
});
