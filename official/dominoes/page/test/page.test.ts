// The dominoes page: the line laid out on the table, which ends a tile fits,
// the move to animate, the news a friend's companion hears, every word in en/uk/ru.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { REACH, endsFor, flatFit, homeNews, layout, newMove, standingNumbers, type Tile } from '../logic.ts';
import type { TableState } from '../../../_table/seats.ts';

(globalThis as any).window = { aiko: { lang: 'ru' } };
const { text, KEYS } = await import('../words.ts');
const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');
const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');

function state(over: Partial<TableState> = {}, view: Record<string, any> = {}): TableState {
  return {
    game: 'dominoes',
    version: 3,
    me: 'guest:1',
    mine: ['guest:1'],
    seats: [],
    playing: true,
    view: { order: ['owner', 'her', 'guest:1'], chain: [], origin: 0, over: false, winners: [], ...view },
    waiting: [],
    legal: {},
    ...over,
  };
}

/** A line where every tile matches the next. */
function line(n: number, doubles = false): Tile[] {
  const out: Tile[] = [];
  let a = 0;
  for (let k = 0; k < n; k++) {
    if (doubles && k % 3 === 1) {
      out.push([a, a]);
      continue;
    }
    const b = (a + 1 + (k % 5)) % 7;
    out.push([a, b]);
    a = b;
  }
  return out;
}

test('the opening tile lies in the middle and doubles lie across', () => {
  const { laid } = layout([[3, 3]], 0);
  assert.deepEqual([laid[0].x, laid[0].z], [0, 0]);
  assert.equal(laid[0].rot, Math.PI / 2);
  const two = layout([[3, 3], [3, 5]], 0).laid;
  assert.deepEqual([two[1].x, two[1].z, two[1].rot], [1.5, 0, 0]); // half the double, then half a tile
});

test('a long line turns at the edge and no two tiles overlap', () => {
  for (const [origin, doubles] of [[0, false], [6, true], [14, false], [14, true], [27, true]] as [number, boolean][]) {
    const { laid } = layout(line(28, doubles), origin);
    assert.equal(laid.length, 28);
    for (const l of laid) assert.ok(Math.abs(l.x) <= REACH + 1, `x ${l.x}`);
    const boxes = laid.map((l) => {
      const across = Math.abs(Math.sin(l.rot)) > 0.5;
      return { x: l.x, z: l.z, hx: across ? 0.5 : 1, hz: across ? 1 : 0.5 };
    });
    for (let i = 0; i < boxes.length; i++)
      for (let j = i + 1; j < boxes.length; j++) {
        const a = boxes[i];
        const b = boxes[j];
        const overlap = Math.abs(a.x - b.x) < a.hx + b.hx - 0.01 && Math.abs(a.z - b.z) < a.hz + b.hz - 0.01;
        assert.ok(!overlap, `tiles ${i} and ${j} overlap at origin ${origin}`);
      }
  }
});

test('a tile that fits both ends asks which', () => {
  const s = state({ legal: { 'guest:1': { place: [{ tile: [2, 5], end: 'left' }, { tile: [2, 5], end: 'right' }, { tile: [1, 2], end: 'left' }] } } });
  assert.deepEqual(endsFor(s, [2, 5]), ['left', 'right']);
  assert.deepEqual(endsFor(s, [1, 2]), ['left']);
  assert.deepEqual(endsFor(s, [6, 6]), []);
});

test('only a new move is animated', () => {
  const a = state({}, { last: { seat: 'owner', action: 'place', n: 3 } });
  const b = state({}, { last: { seat: 'her', action: 'draw', n: 4 } });
  assert.equal(newMove(null, a), null);
  assert.equal(newMove(a, a), null);
  assert.equal(newMove(a, b)?.action, 'draw');
});

test('her news at home once the round ends', () => {
  const on = state();
  const won = state({}, { over: true, winners: ['guest:1:companion'], points: 23, how: 'out', order: ['owner', 'guest:1', 'guest:1:companion'] });
  assert.deepEqual(homeNews(on, won, 'guest:1:companion'), { op: 'news', event: 'game', outcome: 'you won 23 points, someone went out' });
  assert.equal(homeNews(won, won, 'guest:1:companion'), null);
  assert.equal(homeNews(on, won, 'guest:9:companion'), null); // not at this table
  const lost = state({}, { over: true, winners: ['owner'], points: 9, how: 'blocked', order: ['owner', 'guest:1:companion'] });
  assert.equal(homeNews(on, lost, 'guest:1:companion')?.outcome, 'you lost, nobody could move');
});

test('every word is translated and the page keeps the shared lobby', () => {
  for (const key of KEYS) {
    (globalThis as any).window.aiko.lang = 'uk';
    assert.notEqual(text(key), key, `uk: ${key}`);
    (globalThis as any).window.aiko.lang = 'ru';
    assert.notEqual(text(key), key, `ru: ${key}`);
  }
  for (const m of main.matchAll(/\btext\('([^']+)'/g)) assert.ok(KEYS.includes(m[1]), `untranslated: ${m[1]}`);
  for (const id of ['lobby', 'lobby-form', 'name', 'with-her', 'sit', 'start', 'up', 'status', 'boot', 'actions', 'hand', 'board', 'view', 'standing', 'lead', 'tags-mine', 'tags-theirs', 'flat']) {
    assert.match(html, new RegExp(`id="${id}"`), id);
  }
});

// «2D / 3D» (roadmap 6.5.7). Owner, 2026-12-20: small targets on a phone are
// almost impossible to hit, so your tiles are 44 px wide buttons and a
// phone held upright starts on the flat view, the line from above.
test('your tiles are a finger wide and both ends of the line are big buttons', () => {
  assert.match(html, /\.tile \{ display: flex; flex-direction: column; width: 44px; height: 84px;/);
  assert.match(html, /\.felt \.end \{ position: absolute; width: 48px; height: 48px;/);
});

test('the flat line fits its box and stays readable', () => {
  const chain: Tile[] = [[2, 5], [5, 5], [5, 1], [1, 3], [3, 3], [3, 6], [6, 4], [4, 4], [4, 0], [0, 2], [2, 2], [2, 6]];
  const { laid } = layout(chain, 4);
  const { unit, cx } = flatFit(laid, 310, 560);
  const xs = laid.flatMap((l) => [(l.x - cx - 1) * unit, (l.x - cx + 1) * unit]);
  assert.ok(Math.max(...xs.map(Math.abs)) <= 155, 'the line stays inside the box');
  assert.ok(unit >= 12);
  assert.equal(flatFit([], 2000, 2000).unit, 44, 'one tile is never a wall');
});

test('the bar shows tiles left: yours and the fewest any other holds; fewer is better', () => {
  const s = state({ me: 'a' }, { counts: { a: 4, b: 6, c: 2 } });
  assert.deepEqual(standingNumbers(s), { mine: 4, theirs: 2 });
  assert.equal(standingNumbers(state({ me: 'a' }, { counts: { a: 4 } })), null);
  assert.match(main, /drawLead\(leadBar, numbers\.mine, numbers\.theirs, [^;]+, true\)/);
});

test('the switch is kept per device and the tags stand under the hint', () => {
  assert.match(main, /chosenView\('dominoes'/);
  assert.match(main, /switchView\('dominoes'/);
  assert.doesNotMatch(main, /placeLabel/);
  for (const lang of ['uk', 'ru', 'es', 'ja']) {
    (globalThis as any).window.aiko.lang = lang;
    for (const key of ['Tiles left: yours {mine}, the fewest of the others {theirs} (fewer is better)', 'Show in 3D', 'Show flat, from above']) {
      assert.notEqual(text(key), key, `${lang}: ${key}`);
    }
  }
  (globalThis as any).window.aiko.lang = 'ru';
});

test('the flat board is drawn again when the hint grows under it (M446)', () => {
  assert.match(main, /new ResizeObserver\(refit\)/);
});
