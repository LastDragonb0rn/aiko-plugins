// Emulator recheck 2026-12-15 (Aiko case M106): the chess page showed plain
// black for ~4 s while its big script ran and the first frame compiled.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');

test('the page paints a spinner before the script runs, and the board removes it', () => {
  assert.match(html, /<div id="boot"/);
  assert.match(html, /#boot::before \{[^}]*animation: boot-turn/);
  // A module script is deferred, so the spinner is painted first.
  assert.match(html, /<script type="module">\/\*BUNDLE\*\/<\/script>/);
  assert.match(main, /getElementById\('boot'\)\?\.remove\(\)/);
});
