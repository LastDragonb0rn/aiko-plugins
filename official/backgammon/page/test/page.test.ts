// The nardy page: points seen from the person's side, their moves, the
// moves to animate, the news a friend's companion hears, every word in en/uk/ru.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { flatChecker, flatPlace, flatRow, homeNews, movable, movesFrom, mySide, newMoves, rolledAgain, slotOf, standingNumbers } from '../logic.ts';
import type { TableState } from '../../../_table/seats.ts';

(globalThis as any).window = { aiko: { lang: 'ru' } };
const { text, KEYS } = await import('../words.ts');
const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');
const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');

function state(over: Partial<TableState> = {}, view: Record<string, any> = {}): TableState {
  return {
    game: 'nardy',
    version: 3,
    me: 'guest:1',
    mine: ['guest:1'],
    seats: [],
    playing: true,
    view: { sides: [['owner'], ['guest:1']], board: [], turn: 0, moved: [], rolled: [3, 5], winner: -1, ...view },
    waiting: [],
    legal: {},
    ...over,
  };
}

test('each side sees its own head at the near right', () => {
  assert.equal(slotOf(0, 0), 0);
  assert.equal(slotOf(12, 1), 0);
  assert.equal(slotOf(11, 1), 23);
  assert.equal(mySide(state()), 1);
});

test('the person moves only from points the rules allow, to where the dice take them', () => {
  const s = state({ legal: { 'guest:1': { move: [{ at: 12, to: 15, die: 3 }, { at: 12, to: 17, die: 5 }, { at: 20, to: 23, die: 3 }] } } });
  assert.deepEqual([...movable(s)].sort(), [12, 20]);
  assert.deepEqual(movesFrom(s, 12).map((m) => m.to), [15, 17]);
  assert.deepEqual(movesFrom(s, 5), []);
});

test('only new moves are animated, also the ones that ended the other turn', () => {
  const a = state({}, { turn: 0, moved: [{ at: 0, to: 3, die: 3 }] });
  const b = state({}, { turn: 0, moved: [{ at: 0, to: 3, die: 3 }, { at: 3, to: 8, die: 5 }] });
  assert.deepEqual(newMoves(a, b)?.moves, [{ at: 3, to: 8, die: 5 }]);
  assert.equal(newMoves(b, b), null);
  const c = state({}, { turn: 1, moved: [], last: { side: 0, moved: [{ at: 0, to: 3, die: 3 }, { at: 3, to: 8, die: 5 }] } });
  assert.deepEqual(newMoves(a, c)?.moves, [{ at: 3, to: 8, die: 5 }]);
  assert.ok(rolledAgain(a, c));
  assert.ok(!rolledAgain(a, b));
});

test('her news at home once the game ends, with the mars', () => {
  const on = state();
  const won = state({}, { winner: 1, mars: true });
  assert.deepEqual(homeNews(on, won, 'guest:1:companion'), null); // that seat plays on no side here
  const team = state({ mine: ['guest:1', 'guest:1:companion'] }, { sides: [['owner'], ['guest:1', 'guest:1:companion']], winner: 1, mars: true });
  assert.deepEqual(homeNews(on, team, 'guest:1:companion'), { op: 'news', event: 'game', outcome: 'your side won with a mars' });
  assert.equal(homeNews(team, team, 'guest:1:companion'), null);
});

test('every word is translated and the page keeps the shared lobby', () => {
  for (const key of KEYS) {
    (globalThis as any).window.aiko.lang = 'uk';
    assert.notEqual(text(key), key, `uk: ${key}`);
    (globalThis as any).window.aiko.lang = 'ru';
    assert.notEqual(text(key), key, `ru: ${key}`);
  }
  for (const m of main.matchAll(/\btext\('([^']+)'/g)) assert.ok(KEYS.includes(m[1]), `untranslated: ${m[1]}`);
  for (const id of ['lobby', 'lobby-form', 'name', 'with-her', 'sit', 'start', 'up', 'status', 'boot', 'actions', 'board', 'view', 'standing', 'lead', 'tags-mine', 'tags-theirs', 'flat']) {
    assert.match(html, new RegExp(`id="${id}"`), id);
  }
});

// «2D / 3D» (roadmap 6.5.7). Owner, 2026-12-20: small targets on a phone are
// almost impossible to hit. 24 points side by side are 28 px on a 390 px
// phone, so the flat board stands upright: each point a full-width row.
test('the flat board runs the track up the right and down the left, the head at the bottom right', () => {
  assert.deepEqual(flatPlace(0), { column: 'right', row: 11 }, 'your head: bottom right');
  assert.deepEqual(flatPlace(11), { column: 'right', row: 0 });
  assert.deepEqual(flatPlace(12), { column: 'left', row: 0 });
  assert.deepEqual(flatPlace(23), { column: 'left', row: 11 }, 'your home ends at the bottom left');
  const seen = new Set(Array.from({ length: 24 }, (_, s) => JSON.stringify(flatPlace(s))));
  assert.equal(seen.size, 24);
});

test('every point is a finger tall on a phone', () => {
  // The flat box on a 390 x 844 phone with the hint, the bar and the tags above it: ~570 px less the dice bar.
  assert.ok(flatRow(570 - 12 - 36) >= 43);
  assert.ok(flatRow(2000) <= 64);
  // A short phone: the whole board under the seats (M446).
  assert.ok(flatRow(250) * 12 <= 250);
});

test('five checkers and their count stay inside a point (M449)', () => {
  for (const [row, width] of [[20, 155], [16, 155], [44, 180], [64, 250]]) {
    const { size, lap } = flatChecker(row, width);
    assert.ok(size <= row && size >= 13, `size ${size}`);
    // The next checker never hides this one: a lap in per cent of the point did.
    assert.ok(lap < size / 2, `lap ${lap}`);
    assert.ok(5 * size - 4 * lap + 30 <= width, `row ${row}`);
  }
});

test('the bar shows pips to go, yours first; fewer is better', () => {
  assert.deepEqual(standingNumbers(state({}, { pips: [120, 95] })), { mine: 95, theirs: 120 });
  assert.equal(standingNumbers(state()), null);
  assert.match(main, /drawLead\(leadBar, numbers\.mine, numbers\.theirs, [^;]+, true\)/);
});

test('the switch is kept per device, tags stand under the hint, the flat view can bear off', () => {
  assert.match(main, /chosenView\('nardy'/);
  assert.match(main, /switchView\('nardy'/);
  assert.doesNotMatch(main, /placeLabel/);
  assert.match(main, /text\('Bear off'\)/);
  for (const lang of ['uk', 'ru', 'es', 'ja']) {
    (globalThis as any).window.aiko.lang = lang;
    for (const key of ['Bear off', 'Pips to go: yours {mine}, theirs {theirs} (fewer is better)', 'Point {n}', 'Show in 3D', 'Show flat, from above']) {
      assert.notEqual(text(key), key, `${lang}: ${key}`);
    }
  }
  (globalThis as any).window.aiko.lang = 'ru';
});

test('the flat board is drawn again when the hint grows under it (M446)', () => {
  assert.match(main, /new ResizeObserver\(refit\)/);
});
