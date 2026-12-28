// Owner, 2026-12-28: the person could not resign on the board (CH25).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { text } from '../words.ts';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');

test('the person can resign, and is asked first', () => {
  for (const part of ['id="resign"', 'data-aiko="resign"', 'id="quit"', 'data-stay', 'data-resign']) assert.ok(html.includes(part), part);
  assert.match(main, /op: 'resign'/);
  for (const key of ['Resign', 'Resign this game?', 'It will count as your loss', 'Keep playing'])
    for (const lang of ['uk', 'ru', 'es', 'ja']) {
      (globalThis as { window?: unknown }).window = { aiko: { lang } };
      assert.notEqual(text(key), key, `${lang}: ${key}`);
    }
});
