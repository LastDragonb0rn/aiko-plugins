// Battleship's page: cells under a tap, cell names, sides, the shot to
// animate, the news a friend's companion hears, every word in en/uk/ru/es/ja,
// and the flat view with its bar (roadmap 6.5.7).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { aimAt, battleOn, canFire, cellAt, cellMarks, cellName, fireMove, flatLayout, homeNews, mySide, newShot, nudge, sideOf, standingNumbers } from '../logic.ts';
import type { TableState } from '../../../_table/seats.ts';
import { CHARACTER_NAMES } from '../../../_table/words.ts';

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
    for (const lang of ['uk', 'ru', 'es', 'ja']) {
      (globalThis as any).window.aiko.lang = lang;
      // A character's name is spelled the same in Spanish («Aiko»).
      if (lang === 'es' && CHARACTER_NAMES.includes(key)) continue;
      assert.notEqual(text(key), key, `${lang}: ${key}`);
    }
  }
  (globalThis as any).window.aiko.lang = 'ru';
  for (const m of main.matchAll(/\btext\('([^']+)'/g)) assert.ok(KEYS.includes(m[1]), `untranslated: ${m[1]}`);
  for (const id of ['lobby', 'lobby-form', 'name', 'with-her', 'with-her-row', 'with-her-label', 'sit', 'start', 'up', 'status', 'boot', 'flat', 'standing', 'lead', 'tags', 'actions']) {
    assert.match(html, new RegExp(`id="${id}"`), id);
  }
  assert.match(html, /<script type="module">\/\*BUNDLE\*\/<\/script>/);
});

test('seat tags stand in a row under the hint, never on a sea (M179, N5, N8, M237)', () => {
  // Floating labels over the 3D table hid cells and piled up on a phone; the tags are docked now.
  assert.match(html, /<div id="standing">[\s\S]*<div id="tags"><div id="tags-mine"><\/div><div id="tags-theirs"><\/div><\/div>/);
  assert.doesNotMatch(main, /placeLabel\(/);
  assert.match(main, /\(side >= 0 && side !== mine \? tagsTheirs : tagsMine\)\.append\(tag\)/);
  // The status keeps clear of the buttons on a phone (M179, M238).
  assert.match(html, /@media \(max-width: 520px\)/);
});

test('the 3D camera looks steeply down (6.5.7)', () => {
  assert.match(main, /camera\.position\.set\(0, distance \* 0\.9, distance \* 0\.42\)/);
});

// ---- the flat view and the bar (roadmap 6.5.7) -------------------------------------

test('the page starts on the view this device chose, and the switch keeps it', () => {
  assert.match(main, /let mode: ViewMode = chosenView\('battleship', window\.innerWidth, window\.innerHeight\)/);
  assert.match(main, /mode = switchView\('battleship', mode\)/);
  assert.match(html, /<button type="button" id="view"><\/button>/);
});

test('the bar shows the numbers she is told: decks not hit on each side, yours first', () => {
  const standing = [
    { afloat: 8, ships: 10, decks_left: 15, decks: 20, wounded: 1 },
    { afloat: 6, ships: 10, decks_left: 11, decks: 20, wounded: 0 },
  ];
  // The person plays side 1 here: their own numbers come first.
  assert.deepEqual(standingNumbers(state({}, { standing })), { mine: 11, theirs: 15, decks: 20 });
  assert.deepEqual(standingNumbers(state({ me: 'owner' }, { standing })), { mine: 15, theirs: 11, decks: 20 });
  assert.equal(standingNumbers(state()), null);
  assert.ok(battleOn(state({}, { ready: [true, true] })));
  assert.ok(!battleOn(state({}, { ready: [true, false] })));
  assert.match(main, /drawLead\(leadBar, numbers\.mine, numbers\.theirs/);
});

test('the flat view: a tap aims, only «Fire» shoots, and only at an open cell on your turn', () => {
  const open = state({ waiting: ['guest:1'], legal: { 'guest:1': { fire: [[2, 3], [2, 5], [4, 3]] } } });
  assert.equal(fireMove(open, null), null, 'nothing aimed: Fire does nothing');
  const aim = aimAt(open, [2, 3]);
  assert.deepEqual(aim, [2, 3]);
  assert.deepEqual(fireMove(open, aim), { op: 'act', seat: 'guest:1', action: 'fire', cell: [2, 3] });
  assert.equal(aimAt(open, [0, 0]), null, 'a cell already shot cannot be aimed at');
  // Their turn now: the aim goes, and Fire sends nothing.
  const theirs = state({ waiting: ['owner'], legal: { owner: { fire: [[2, 3]] } } });
  assert.equal(aimAt(theirs, aim), null);
  assert.equal(fireMove(theirs, [2, 3]), null);
  // The 48 px nudges move the aim past cells already shot; at the edge it stays.
  assert.deepEqual(nudge(open, [2, 3], 0, 1), [2, 5]);
  assert.deepEqual(nudge(open, [2, 3], 1, 0), [4, 3]);
  assert.deepEqual(nudge(open, [2, 3], -1, 0), [2, 3]);
  // The page wires it so: a cell button aims, the Fire button sends fireMove.
  assert.match(main, /aim = aimAt\(client\.current, cell\)/);
  assert.match(main, /const move = fireMove\(client\.current, aim\)/);
});

test('the flat view: cells big on a phone, buttons a finger wide', () => {
  // 390 x 844 phone, the area under the bar and above «Fire»: their sea as wide as it can be.
  const phone = flatLayout(378, 660);
  assert.ok(phone.stacked);
  assert.equal(phone.cell, 36);
  assert.ok(phone.small >= 12 && phone.small < phone.cell, `your sea ${phone.small}`);
  // From 458 px across a cell is a full 44 px tap target.
  assert.ok(flatLayout(460, 900).cell >= 44);
  // A tablet that chose flat: the seas side by side, the same size.
  const tablet = flatLayout(1268, 600);
  assert.ok(!tablet.stacked);
  assert.equal(tablet.cell, tablet.small);
  assert.ok(tablet.cell >= 44);
  assert.match(html, /\.fire-row button \{ min-width: 48px; min-height: 48px; \}/);
});

test('an upright phone keeps the seas stacked when the hint grows (M326)', () => {
  // The area under a three-line hint is as wide as it is tall: still one sea over the other.
  const squeezed = flatLayout(378, 380, 22, true);
  assert.ok(squeezed.stacked);
  assert.ok(squeezed.cell > squeezed.small);
  assert.match(main, /window\.innerWidth < window\.innerHeight,\s+window\.innerHeight < SHORT/);
});

test('on a short phone both seas fit: yours is a small map beside theirs (M446)', () => {
  const [width, height] = [324, 270];
  const { stacked, cell, small, map } = flatLayout(width, height, 22, true, true);
  assert.ok(!stacked && map);
  assert.ok(cell >= 18, `their cell ${cell}`);
  assert.ok(small >= 8 && small < cell, `your cell ${small}`);
  assert.ok(18 + 12 + 10 * (cell + small) <= width);
  assert.ok(22 + 18 + 10 * cell <= height);
});

test('a flat sea shows ships, hits, misses, sunk ships and the cleared cells around them', () => {
  const marks = cellMarks({ ships: [[[0, 0], [0, 1]], [[5, 5]]], hits: [[0, 0], [5, 5]], misses: [[9, 9]], cleared: [[4, 4]], sunk: [[[5, 5]]] });
  assert.equal(marks.get('0,0'), 'hit');
  assert.equal(marks.get('0,1'), 'ship');
  assert.equal(marks.get('5,5'), 'sunk');
  assert.equal(marks.get('9,9'), 'miss');
  assert.equal(marks.get('4,4'), 'dot');
  assert.equal(marks.get('3,3'), undefined);
});

test('the flat board is drawn again when the hint grows under it (M446)', () => {
  assert.match(main, /new ResizeObserver\(refit\)/);
});
