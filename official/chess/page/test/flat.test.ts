// «2D / 3D» (roadmap 6.5.7). Owner, 2026-12-20: small targets on a phone are
// almost impossible to hit, so a phone held upright starts on a flat board
// seen from above, squares 44 px or more on a 390 px screen: tap a piece,
// then one of its lit squares. Chess 2.0 (owner, 2026-12-23)
// drew it anew: the 3D board's wood, bigger, with the players beside it.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { chooseMove, displayOrder, isDark, lastMoveSquares, movable, nameOf, pieceSvg, shares, squareOf, squareSize, targets } from '../flat.ts';

const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');
const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');

test('the flat board has the person\'s side at the bottom, as the 3D board does', () => {
  const white = displayOrder(true);
  assert.equal(nameOf(white[0]), 'a8');
  assert.equal(nameOf(white[56]), 'a1');
  assert.equal(nameOf(white[63]), 'h1');
  const black = displayOrder(false);
  assert.equal(nameOf(black[0]), 'h1');
  assert.equal(nameOf(black[56]), 'h8');
  assert.equal(nameOf(black[63]), 'a8');
  assert.equal(new Set(black).size, 64);
  assert.ok(isDark(squareOf('a1')) && !isDark(squareOf('h1')), 'a light square at each player\'s right hand');
});

test('every square is a finger wide on a phone', () => {
  assert.ok(squareSize(390 - 24, 560) >= 44);
  assert.ok(squareSize(1280, 700) <= 96);
});

test('a tap picks a piece, lights its squares, a lit square plays the move; a pawn becomes a queen', () => {
  const legal = ['e2e4', 'e2e3', 'g1f3', 'g1h3', 'a7a8q', 'a7a8r', 'a7a8b', 'a7a8n'];
  assert.deepEqual([...movable(legal)].map(nameOf).sort(), ['a7', 'e2', 'g1']);
  assert.deepEqual([...targets(legal, squareOf('g1'))].map(nameOf).sort(), ['f3', 'h3']);
  assert.equal(targets(legal, null).size, 0);
  assert.equal(chooseMove(legal, squareOf('e2'), squareOf('e4')), 'e2e4');
  assert.equal(chooseMove(legal, squareOf('a7'), squareOf('a8')), 'a7a8q');
  assert.equal(chooseMove(legal, squareOf('e2'), squareOf('e5')), undefined);
  assert.deepEqual([...lastMoveSquares([{ uci: 'g1f3' }])].map(nameOf), ['g1', 'f3']);
});

test('pieces are shapes, not font glyphs (one font\'s black king is hollow)', () => {
  for (const code of 'KQRBNPkqrbnp') assert.match(pieceSvg(code), /^<svg viewBox="0 0 45 45"/, code);
  assert.match(pieceSvg('K'), /class="w"/);
  assert.match(pieceSvg('k'), /class="b"/);
  assert.equal(pieceSvg(''), '');
});

test('the bar: your chance left, hers right, from white\'s chance', () => {
  assert.deepEqual(shares(64, true), { mine: 64, theirs: 36 });
  assert.deepEqual(shares(64, false), { mine: 36, theirs: 64 });
  assert.deepEqual(shares(101, true), { mine: 100, theirs: 0 });
});

test('the page has the switch, both views share one tap', () => {
  assert.match(html, /id="view"/);
  assert.match(html, /id="lead" data-aiko="win_bar"/);
  assert.match(main, /chosenView\('chess'/);
  assert.match(main, /switchView\('chess'/);
  assert.equal([...main.matchAll(/tapSquare\(/g)].length, 3);
  // A square rebuilt between press and release loses the tap: same state, same board.
  assert.match(main, /if \(drawn === flatDrawn && flat\.firstChild\) return;/);
});

test('the new words are in uk, ru, es and ja', async () => {
  (globalThis as any).window = { aiko: { lang: 'ru' } };
  const { text } = await import('../words.ts');
  const keys = ['Chance of winning: yours {mine}%, hers {theirs}%', 'New game', 'Which side do you play?', 'The game on the board will end', 'White', 'Black', 'Turn', 'Pin', 'Settings', 'Animations', 'Sound', 'Who is winning', 'You', 'Companion', 'Moves', 'Show in 3D', 'Show flat, from above'];
  for (const lang of ['uk', 'ru', 'es', 'ja']) {
    (globalThis as any).window.aiko.lang = lang;
    for (const key of keys) assert.notEqual(text(key), key, `${lang}: ${key}`);
  }
  (globalThis as any).window.aiko.lang = 'ru';
  assert.equal(text('Chance of winning: yours {mine}%, hers {theirs}%', { mine: '42', theirs: '58' }), 'Шанс на победу: ваш 42%, её 58%');
  for (const key of [...main.matchAll(/\btext\('([^']+)'/g)].map((m) => m[1])) assert.notEqual(text(key), key, `ru: ${key}`);
});

test('the pieces are tinted by the page: every colour in a shape is a variable', () => {
  for (const code of 'KQRBNPkqrbnp') assert.doesNotMatch(pieceSvg(code), /#[0-9a-f]{3}|style=/i, code);
});

test('the page and the script agree on what a wide screen is', () => {
  const query = '(min-width: 900px) and (orientation: landscape)';
  assert.ok(html.includes(`@media ${query}`) && main.includes(`matchMedia('${query}')`));
});

test('a hint of three lines pushes the board down on a short phone, it never lies over the names (M446)', () => {
  assert.match(html, /grid-auto-rows: max-content/);
});
