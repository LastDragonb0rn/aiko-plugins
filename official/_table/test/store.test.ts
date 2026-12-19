// A sandboxed frame with no same origin throws on any use of localStorage:
// the table pages must load and keep their settings anyway.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

test('the settings live on when localStorage throws', async () => {
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    get() {
      throw new DOMException("Failed to read the 'localStorage' property from 'Window'", 'SecurityError');
    },
  });
  const { keep, recall } = await import('../store.ts');
  assert.equal(recall('aiko.test.sound'), null);
  keep('aiko.test.sound', 'off');
  assert.equal(recall('aiko.test.sound'), 'off');
  delete (globalThis as any).localStorage;
});

test('no table page touches localStorage directly', () => {
  const files = ['../client.ts', ...['cards', 'battleship', 'backgammon', 'reversi', 'dominoes'].map((g) => `../../${g}/page/main.ts`)];
  for (const file of files) {
    const code = readFileSync(new URL(file, import.meta.url), 'utf8');
    assert.doesNotMatch(code, /localStorage/, file);
  }
});
