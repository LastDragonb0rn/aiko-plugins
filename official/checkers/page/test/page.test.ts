// The checkers page: shows a spinner before its big script runs (chess M106),
// and every word it shows exists in English, Ukrainian and Russian.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { text, KEYS } from '../words.ts';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');

test('the page paints a spinner before the script runs, and the board removes it', () => {
  assert.match(html, /<div id="boot"/);
  assert.match(html, /<script type="module">\/\*BUNDLE\*\/<\/script>/);
  assert.match(main, /getElementById\('boot'\)\?\.remove\(\)/);
});

test('every word on the page is translated', () => {
  for (const key of KEYS) {
    assert.notEqual(text(key, 'uk'), key, `uk: ${key}`);
    assert.notEqual(text(key, 'ru'), key, `ru: ${key}`);
  }
  const used = [...main.matchAll(/\btext\('([^']+)'\)/g)].map((m) => m[1]);
  for (const key of used) assert.ok(KEYS.includes(key), `untranslated: ${key}`);
  assert.equal(text('Your move: you must take', 'ru'), 'Ваш ход: нужно бить');
  assert.equal(text('she won', 'en'), 'You lost');
});

test('the players push the pieces, never carry them', () => {
  assert.match(main, /pushLeg\(/);
  assert.doesNotMatch(main, /carrySpot/);
});

// Bug (aisuka M197): on the first open, taps did nothing for minutes. A
// move's animation that never settled kept the board busy, and a frame that
// threw stopped the loop that every walk and slide waits on.
test('no move can hold the board: moves are time-limited and the frame loop survives a throw', () => {
  assert.match(main, /limitMs: MOVE_LIMIT_MS/);
  assert.match(main, /everyFrame\(/);
  assert.doesNotMatch(main, /requestAnimationFrame\(frameLoop\)/);
  assert.match(main, /\.catch\(\(\) => refresh\(\)\)/);
});
