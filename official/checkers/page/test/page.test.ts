// The checkers page: shows a spinner before its big script runs (chess M106),
// and every word it shows exists in English, Ukrainian and Russian.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { text, KEYS } from '../words.ts';
import { CHARACTER_NAMES } from '../../../_table/words.ts';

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
    // A character's name is written the same in Spanish.
    if (!CHARACTER_NAMES.includes(key)) assert.notEqual(text(key, 'es'), key, `es: ${key}`);
    assert.notEqual(text(key, 'ja'), key, `ja: ${key}`);
  }
  for (const key of ['Pieces left: yours {mine}, hers {theirs}', 'Your move: tap a piece, then a lit square', 'Your move: you must take; tap a piece, then a lit square']) {
    assert.ok(KEYS.includes(key), `untranslated: ${key}`);
  }
  assert.equal(text('Pieces left: yours {mine}, hers {theirs}', 'ru', { mine: 9, theirs: 7 }), 'Шашек осталось: ваших 9, её 7');
  const used = [...main.matchAll(/\btext\('([^']+)'\)/g)].map((m) => m[1]);
  for (const key of used) assert.ok(KEYS.includes(key), `untranslated: ${key}`);
  assert.equal(text('Your move: you must take', 'ru'), 'Ваш ход: нужно бить');
  assert.equal(text('she won', 'en'), 'You lost');
});

test('the players push the pieces, never carry them', () => {
  assert.match(main, /pushLeg\(/);
  assert.doesNotMatch(main, /carrySpot/);
});

// Bug (aisuka M198): on the first open, taps did nothing for minutes. A
// move's animation that never settled kept the board busy, and a frame that
// threw stopped the loop that every walk and slide waits on.
test('no move can hold the board: moves are time-limited and the frame loop survives a throw', () => {
  assert.match(main, /limitMs: MOVE_LIMIT_MS/);
  assert.match(main, /everyFrame\(/);
  assert.doesNotMatch(main, /requestAnimationFrame\(frameLoop\)/);
  assert.match(main, /\.catch\(\(\) => refresh\(\)\)/);
});

// Roadmap 6.3.24: checkers in the chess 2.0 look (cases CK12-CK14).
test('the page has the chess 2.0 parts: players, move list, one row of buttons, a menu her pointer can open', () => {
  for (const part of ['id="her"', 'id="you"', '<ol id="moves">', 'id="new"', 'id="pin"', 'id="more"', 'id="menu"', 'id="start"', 'data-bar', 'data-aiko="sound"', 'data-aiko="animations"', 'data-aiko="new_white"']) {
    assert.ok(html.includes(part), part);
  }
  assert.match(main, /aikoApp !== 'highlight'/);
  assert.match(main, /state\.her_name/);
  assert.doesNotMatch(html, /class="hud"|class="tools"/);
});

// Owner, 2026-12-28: the person could not resign on the board.
test('the person can resign, and is asked first', () => {
  for (const part of ['id="resign"', 'data-aiko="resign"', 'id="quit"', 'data-stay', 'data-resign']) assert.ok(html.includes(part), part);
  assert.match(main, /op: 'resign'/);
  for (const key of ['Resign', 'Resign this game?', 'It will count as your loss', 'Keep playing']) assert.ok(KEYS.includes(key), key);
});
