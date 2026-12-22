// Owner, 2026-12-22 (CH12): a tap on a square turned the 3D board a little.
// The view is pinned unless the person asks to turn it, and a pinned view stays.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import * as THREE from 'three';
import { applyView, keepView, pinnedView, turned, viewOf, VIEW_KEY } from '../pin.ts';
import { keep } from '../../../_table/store.ts';

const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');
const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');

test('the board opens pinned, and only the button lets it turn', () => {
  assert.match(main, /let pinned = true;/);
  assert.match(main, /controls\.enabled = !pinned;/);
  assert.match(html, /id="pin"/);
  // The flat board does not turn, so it has no such button.
  assert.match(html, /body\[data-view="flat"\] #pin \{ display: none; \}/);
});

test('a pinned view comes back the same, and from the other side when the colours change', () => {
  assert.equal(pinnedView(), null);
  const camera = new THREE.PerspectiveCamera();
  const target = new THREE.Vector3(0, 0, 1.4);
  camera.position.set(3, 8, 10);
  const view = viewOf(camera, target, 1, 10);
  keepView(view);
  const again = new THREE.PerspectiveCamera();
  applyView(again, target, 1, 10, pinnedView()!);
  assert.ok(again.position.distanceTo(camera.position) < 1e-6);
  applyView(again, new THREE.Vector3(0, 0, -1.4), -1, 10, pinnedView()!);
  assert.ok(again.position.distanceTo(new THREE.Vector3(-3, 8, -10)) < 1e-6);
  // A screen that needs the camera farther away keeps the angle and the zoom.
  applyView(again, target, 1, 20, pinnedView()!);
  assert.ok(Math.abs(again.position.distanceTo(target) - 2 * camera.position.distanceTo(target)) < 1e-6);
});

test('a broken kept view is no view', () => {
  for (const bad of ['{', '{"turn":1}', '{"turn":1,"tilt":1,"zoom":0}']) {
    keep(VIEW_KEY, bad);
    assert.equal(pinnedView(), null, bad);
  }
});

test('turning the board does not also tap a square', () => {
  assert.equal(turned({ x: 10, y: 10 }, { x: 14, y: 12 }), false);
  assert.equal(turned({ x: 10, y: 10 }, { x: 40, y: 12 }), true);
  assert.equal(turned(null, { x: 40, y: 12 }), false);
});

test('a draw says why, in every language', async () => {
  (globalThis as any).window = { aiko: { lang: 'en' } };
  const { text } = await import('../words.ts');
  const { resultKey } = await import('../words.ts');
  assert.equal(resultKey('draw', 'stalemate'), 'draw: stalemate');
  assert.equal(resultKey('draw', 'material'), 'draw: material');
  assert.equal(resultKey('draw', undefined), 'draw', 'an older plugin server');
  assert.equal(resultKey('she won', ''), 'she won');
  const keys = ['draw: stalemate', 'draw: material', 'Turn the board', 'Pin this view'];
  for (const lang of ['uk', 'ru', 'es', 'ja']) {
    (globalThis as any).window.aiko.lang = lang;
    for (const key of keys) assert.notEqual(text(key), key, `${lang}: ${key}`);
  }
  (globalThis as any).window.aiko.lang = 'ru';
  assert.equal(text('draw: stalemate'), 'Ничья: пат. Ходить некуда, но шаха королю нет');
});
