// Battleship's page: cells under a tap, cell names, sides, the shot to
// animate, the news a friend's companion hears, and every word in en/uk/ru.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { canFire, cellAt, cellName, homeNews, mySide, newShot, sideOf } from '../logic.ts';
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
