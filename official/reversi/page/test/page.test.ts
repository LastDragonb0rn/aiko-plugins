// The reversi page: cells under a tap, where the person may place, the move
// to animate, the news a friend's companion hears, every word in en/uk/ru.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { canPlace, cellAt, cellName, homeNews, mySide, newMove } from '../logic.ts';
import type { TableState } from '../../../_table/seats.ts';

(globalThis as any).window = { aiko: { lang: 'ru' } };
const { text, KEYS } = await import('../words.ts');
const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');
const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');

function state(over: Partial<TableState> = {}, view: Record<string, any> = {}): TableState {
  return {
    game: 'reversi',
    version: 3,
    me: 'guest:1',
    mine: ['guest:1'],
    seats: [],
    playing: true,
    view: { sides: [['owner'], ['guest:1']], turn: 1, counts: [2, 2], over: false, winner: -1, ...view },
    waiting: [],
    legal: {},
    ...over,
  };
}

test('a tap finds its cell and the page looks from the person side', () => {
  assert.deepEqual(cellAt(-3.9, -3.9, 1), [0, 0]);
  assert.deepEqual(cellAt(3.9, 0.1, 1), [4, 7]);
  assert.equal(cellAt(4.1, 0, 1), null);
  assert.equal(mySide(state()), 1);
  assert.equal(mySide(state({ me: 'nobody' })), 0);
  assert.equal(cellName([3, 4]), 'e4');
});

test('the person places only where the rules allow', () => {
  const s = state({ legal: { 'guest:1': { place: [[2, 3], [4, 5]] } } });
  assert.ok(canPlace(s, [2, 3]));
  assert.ok(!canPlace(s, [3, 3]));
  assert.ok(!canPlace(state(), [2, 3]));
});

test('only a new move is animated', () => {
  const a = state({}, { last: { seat: 'owner', cell: [2, 3], flipped: [[3, 3]] } });
  const b = state({}, { last: { seat: 'guest:1', cell: [2, 2], flipped: [[3, 3]] } });
  assert.equal(newMove(null, a), null);
  assert.equal(newMove(a, a), null);
  assert.deepEqual(newMove(a, b)?.cell, [2, 2]);
});

test('her news at home once the game ends, with the score', () => {
  const on = state();
  const won = state({}, { over: true, winner: 1, counts: [20, 44] });
  assert.equal(homeNews(on, won, 'guest:1:companion'), null); // that seat plays on no side here
  const team = state({}, { sides: [['owner'], ['guest:1', 'guest:1:companion']], over: true, winner: 1, counts: [20, 44] });
  assert.deepEqual(homeNews(on, team, 'guest:1:companion'), { op: 'news', event: 'game', outcome: 'your side won, 20:44' });
  assert.equal(homeNews(team, team, 'guest:1:companion'), null);
  const draw = state({}, { sides: [['owner'], ['guest:1', 'guest:1:companion']], over: true, winner: -2, counts: [32, 32] });
  assert.deepEqual(homeNews(on, draw, 'guest:1:companion')?.outcome, 'a draw, 32:32');
});

test('every word is translated and the page keeps the shared lobby', () => {
  for (const key of KEYS) {
    (globalThis as any).window.aiko.lang = 'uk';
    assert.notEqual(text(key), key, `uk: ${key}`);
    (globalThis as any).window.aiko.lang = 'ru';
    assert.notEqual(text(key), key, `ru: ${key}`);
  }
  for (const m of main.matchAll(/\btext\('([^']+)'/g)) assert.ok(KEYS.includes(m[1]), `untranslated: ${m[1]}`);
  for (const id of ['lobby', 'lobby-form', 'name', 'with-her', 'sit', 'start', 'up', 'status', 'boot', 'labels', 'actions', 'board']) {
    assert.match(html, new RegExp(`id="${id}"`), id);
  }
});
