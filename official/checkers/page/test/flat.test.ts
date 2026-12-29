// «2D / 3D» (roadmap 6.5.7). Owner, 2026-12-20: small targets on a phone are
// almost impossible to hit, so a phone held upright starts on a flat board
// seen from above, where every square is at least 44 px wide on a 390 px
// screen: tap a piece, then one of its lit squares.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { chooseMove, displayOrder, isDark, lastMoveSquares, movable, piecesLeft, squareSize, targets } from '../flat.ts';
import { squareOf } from '../push.ts';

const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');
const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');

test('the flat board has the person\'s side at the bottom, as the 3D board does', () => {
  const white = displayOrder(true);
  assert.equal(white[0], squareOf('a8'), 'white: a8 top left');
  assert.equal(white[56], squareOf('a1'), 'white: a1 bottom left');
  assert.equal(white[63], squareOf('h1'));
  const black = displayOrder(false);
  assert.equal(black[0], squareOf('h1'), 'black: h1 top left');
  assert.equal(black[56], squareOf('h8'), 'black: h8 bottom left');
  assert.equal(black[63], squareOf('a8'));
  assert.equal(new Set(white).size, 64);
  assert.equal(new Set(black).size, 64);
  // Eastern European draughts: a1 is dark, and both sides see a dark square at their bottom left.
  assert.ok(isDark(squareOf('a1')));
  assert.ok(isDark(white[56]) && isDark(black[56]));
});

test('every square is a finger wide on a phone: 44 px or more at 390 px', () => {
  // The flat box on a 390 x 844 phone: the full width less 24 px of frame, ~560 px high.
  assert.ok(squareSize(390 - 24, 560) >= 44);
  assert.ok(squareSize(360 - 24, 560) >= 42, 'a small Android phone still gets 42 px');
  assert.ok(squareSize(1280, 700) <= 76, 'a PC board stays a board');
});

test('a tap picks a piece that can move, lights its squares, and a lit square plays the move', () => {
  const legal = ['c3-b4', 'c3-d4', 'e3-d4', 'e3-f4'];
  assert.deepEqual([...movable(legal)].sort(), [squareOf('c3'), squareOf('e3')].sort());
  assert.deepEqual([...targets(legal, squareOf('c3'))].sort(), [squareOf('b4'), squareOf('d4')].sort());
  assert.equal(targets(legal, null).size, 0);
  assert.equal(chooseMove(legal, squareOf('e3'), squareOf('d4')), 'e3-d4');
  assert.equal(chooseMove(legal, squareOf('e3'), squareOf('b4')), undefined);
  // Two capture lines ending on the same square: the longer one.
  assert.equal(chooseMove(['a1:c3', 'a1:c3:e5:c3'], squareOf('a1'), squareOf('c3')), 'a1:c3:e5:c3');
});

test('the «who is winning» bar counts the pieces left, the person\'s first', () => {
  const squares = Array(64).fill('');
  squares[0] = 'w';
  squares[2] = 'W';
  squares[63] = 'b';
  assert.deepEqual(piecesLeft(squares, true), { mine: 2, theirs: 1 });
  assert.deepEqual(piecesLeft(squares, false), { mine: 1, theirs: 2 });
  assert.deepEqual([...lastMoveSquares([{ uci: 'c3:e5:g3' }])], [squareOf('c3'), squareOf('e5'), squareOf('g3')]);
  assert.equal(lastMoveSquares([]).size, 0);
});

test('the page has the «2D / 3D» switch, the bar under the hint, and both views use one tap', () => {
  assert.match(html, /id="view"/);
  assert.match(html, /id="lead"/);
  assert.match(html, /body\[data-view="flat"\] #stage \{ visibility: hidden; \}/);
  assert.match(main, /chosenView\('checkers'/);
  assert.match(main, /switchView\('checkers'/);
  assert.match(main, /drawLead\(/);
  // The 3D raycast and the flat squares both end in tapSquare.
  assert.equal([...main.matchAll(/tapSquare\(/g)].length, 3);
});

test('a hint of three lines pushes the board down on a short phone, it never lies over the names (M446)', () => {
  assert.match(html, /grid-auto-rows: max-content/);
});

test('how to tap is explained only until the first move (M446)', () => {
  assert.match(main, /mode === 'flat' && !state\?\.moves\.some\(\(move\) => move\.by !== 'her'\)/);
});
