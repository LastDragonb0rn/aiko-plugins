// Battleship's page: cells under a tap, cell names, sides, the shot to
// animate, the news a friend's companion hears, and every word in en/uk/ru.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { besideLabels, canFire, cellAt, cellName, clearOfSeas, homeNews, mySide, newShot, sideOf } from '../logic.ts';
import type { TableState } from '../../../_table/seats.ts';

(globalThis as any).window = { aiko: { lang: 'ru' } };
const { text, KEYS } = await import('../words.ts');
const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');
const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');

function state(over: Partial<TableState> = {}, view: Record<string, any> = {}): TableState {
  return {
    game: 'Battleship',
    version: 3,
    me: 'guest:1',
    mine: ['guest:1', 'guest:1:companion'],
    seats: [],
    playing: true,
    view: { sides: [['owner', 'her'], ['guest:1', 'guest:1:companion']], winner: -1, ...view },
    waiting: [],
    legal: {},
    ...over,
  };
}

test('a tap finds its cell, and only an open one can be fired at', () => {
  assert.deepEqual(cellAt(-0.99, -0.99, 0.2), [0, 0]);
  assert.deepEqual(cellAt(0.05, 0.25, 0.2), [6, 5]);
  assert.equal(cellAt(1.01, 0, 0.2), null);
  const s = state({ legal: { 'guest:1': { fire: [[6, 5]] } } });
  assert.ok(canFire(s, [6, 5]));
  assert.ok(!canFire(s, [0, 0]));
});

test('cells are named the way players say them', () => {
  assert.equal(cellName([4, 4], 'ru'), 'Д5');
  assert.equal(cellName([9, 9], 'uk'), 'К10');
  assert.equal(cellName([0, 1], 'en'), 'B1');
});

test('the page looks from the person\'s own side', () => {
  const s = state();
  assert.equal(sideOf(s, 'guest:1:companion'), 1);
  assert.equal(mySide(s), 1);
  assert.equal(mySide(state({ me: 'guest:9' })), 0);
});

test('only a new shot is animated', () => {
  const a = state({}, { last: { seat: 'owner', side: 0, cell: [1, 1], result: 'miss' } });
  const b = state({ version: 4 }, { last: { seat: 'guest:1', side: 1, cell: [2, 2], result: 'hit' } });
  assert.equal(newShot(a, a), null);
  assert.deepEqual(newShot(a, b)?.cell, [2, 2]);
  assert.equal(newShot(null, state()), null);
});

test('her news at home once the battle ends', () => {
  const on = state();
  const won = state({}, { winner: 1 });
  assert.deepEqual(homeNews(on, won, 'guest:1:companion'), { op: 'news', event: 'game', outcome: 'your side won' });
  assert.equal(homeNews(won, won, 'guest:1:companion'), null);
  assert.equal(homeNews(on, on, 'guest:1:companion'), null);
});

test('every word is translated and the page keeps the shared lobby', () => {
  for (const key of KEYS) {
    (globalThis as any).window.aiko.lang = 'uk';
    assert.notEqual(text(key), key, `uk: ${key}`);
    (globalThis as any).window.aiko.lang = 'ru';
    assert.notEqual(text(key), key, `ru: ${key}`);
  }
  for (const m of main.matchAll(/\btext\('([^']+)'/g)) assert.ok(KEYS.includes(m[1]), `untranslated: ${m[1]}`);
  for (const id of ['lobby', 'lobby-form', 'name', 'with-her', 'with-her-row', 'with-her-label', 'sit', 'start', 'up', 'status', 'boot', 'labels', 'actions']) {
    assert.match(html, new RegExp(`id="${id}"`), id);
  }
  assert.match(html, /<script type="module">\/\*BUNDLE\*\/<\/script>/);
});

test('a seat label on a phone never lies over a sea (M179)', () => {
  const theirs = { left: 40, top: 140, right: 330, bottom: 330 };
  const yours = { left: 20, top: 430, right: 345, bottom: 712 };
  // Your label over your sea's last rows goes just below the sea.
  assert.equal(clearOfSeas(195, 720, 150, 50, [theirs, yours], 64, 800), 712 + 6 + 50);
  // Their label over their sea's first rows goes into the gap between the seas.
  assert.equal(clearOfSeas(195, 170, 120, 50, [theirs, yours], 64, 800), 330 + 6 + 50);
  // No room below: just above the sea instead.
  assert.equal(clearOfSeas(195, 720, 150, 50, [yours], 64, 740), 430 - 6);
  // A label already clear stays where it is.
  assert.equal(clearOfSeas(195, 400, 120, 50, [theirs, yours], 64, 800), 400);
});

test('two seat labels on a phone never lie on top of each other (N5)', () => {
  const theirs = { left: 40, top: 140, right: 330, bottom: 330 };
  const yours = { left: 20, top: 430, right: 345, bottom: 712 };
  // Her label went into the gap first; yours, with no room below your sea, found it taken.
  const hers = clearOfSeas(195, 170, 120, 50, [theirs, yours], 64, 740);
  const herBox = { left: 135, right: 255, top: hers - 50, bottom: hers };
  const mine = clearOfSeas(195, 720, 150, 50, [theirs, yours, herBox], 64, 740);
  const myBox = { left: 120, right: 270, top: mine - 50, bottom: mine };
  const apart = myBox.bottom <= herBox.top || herBox.bottom <= myBox.top;
  assert.ok(apart, `labels at ${hers} and ${mine} overlap`);
  for (const sea of [theirs, yours]) assert.ok(myBox.bottom <= sea.top || sea.bottom <= myBox.top, 'and off the seas');
});

test('the page keeps seat labels off the seas and the status clear of the sound button', () => {
  assert.match(main, /clearOfSeas\(/);
  assert.match(html, /@media \(max-width: 520px\)/);
});

test('a seat label keeps off the letters and numbers of a sea too (N8)', () => {
  // The marks plane is 1.2 seas wide, shifted 0.1 sea to the far left: it reaches 0.7 sea past the
  // centre on the far and left sides, so the box a label keeps out of starts at -1.4 half-seas.
  assert.match(main, /PlaneGeometry\(SEA \* 1\.2, SEA \* 1\.2\), marksMaterial/);
  assert.match(main, /new THREE\.Vector3\(-SEA \* 0\.1, 0\.006, -SEA \* 0\.1\)/);
  assert.match(main, /for \(const dx of \[-1\.4, 1\]\)/);
  assert.match(main, /for \(const dz of \[-1\.4, 1\]\)/);
});

test('two seat labels with no free row stand side by side, never on each other (M237)', () => {
  // Phone 412 px wide; the seas with their letters leave only a narrow gap, so both labels end up in it.
  const theirs = { left: 20, top: 120, right: 392, bottom: 400 };
  const yours = { left: 20, top: 452, right: 392, bottom: 780 };
  const herBox = { left: 121, right: 291, top: 396, bottom: 446 };
  const { x, moved } = besideLabels(206, 446, 170, 50, [herBox], [theirs, yours], 412);
  const hers = moved ? { left: moved.x - 85, right: moved.x + 85 } : herBox;
  const mine = { left: x - 85, right: x + 85 };
  assert.ok(mine.right <= hers.left || hers.right <= mine.left, `overlap: mine ${x}, hers ${moved?.x}`);
  for (const box of [mine, hers]) assert.ok(box.left >= 0 && box.right <= 412, `off screen: ${box.left}..${box.right}`);
  // Room beside it: only the new label moves.
  const wide = besideLabels(500, 446, 170, 50, [{ left: 415, right: 585, top: 396, bottom: 446 }], [], 1200);
  assert.equal(wide.moved, undefined);
  // Nothing in the way: it stays put.
  assert.deepEqual(besideLabels(206, 446, 170, 50, [], [theirs, yours], 412), { x: 206 });
});
