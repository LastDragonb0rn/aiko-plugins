// Owner, 2026-12-22 (CH12): a tap on a square turned the 3D board a little.
// The view is pinned unless the person asks to turn it, and a pinned view stays.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import * as THREE from 'three';
import { applyView, keepView, pinnedView, turned, viewOf, viewKey, pinBoard } from '../pin.ts';
import { keep } from '../../../_table/store.ts';

for (const game of ['chess', 'checkers']) {
  const main = readFileSync(new URL(`../../../${game}/page/main.ts`, import.meta.url), 'utf8');
  const html = readFileSync(new URL(`../../../${game}/page/index.html`, import.meta.url), 'utf8');
  test(`${game}: the 3D board is pinned with its own button, hidden on the flat board`, () => {
    assert.match(main, new RegExp(`pinBoard\\(\\{ game: '${game}'`));
    assert.match(main, /pin\.fitted\(personSide\)/);
    assert.match(main, /if \(pin\.wasTurn\(event\)\) return;/);
    assert.match(html, /id="pin"/);
    assert.match(html, /body\[data-view="flat"\] #pin \{ display: none; \}/);
  });
}

test('it opens pinned; the button lets it turn, then keeps the view', () => {
  const on: Record<string, (event: any) => void> = {};
  const element = (name: string) =>
    ({ textContent: '', attrs: {} as Record<string, string>, setAttribute(k: string, v: string) { this.attrs[k] = v; }, addEventListener: (type: string, run: any) => void (on[`${name} ${type}`] = run) }) as any;
  const button = element('button');
  const camera = new THREE.PerspectiveCamera();
  camera.position.set(0, 8, 10);
  const controls = { enabled: true, enableDamping: true, target: new THREE.Vector3(), update: () => void (camera.position.x += 5) };
  const pin = pinBoard({ game: 'test', camera, controls, canvas: element('canvas'), button, text: (key) => key });
  pin.fitted(1);
  const slide = () => {
    on['canvas pointerdown']({ isPrimary: true, clientX: 0, clientY: 0 });
    return pin.wasTurn({ clientX: 60, clientY: 0 } as PointerEvent);
  };
  assert.equal(controls.enabled, false);
  assert.equal(button.textContent, 'Turn the board');
  assert.equal(slide(), false, 'pinned, a finger that slides is still a tap');
  on['button click']({});
  assert.equal(controls.enabled, true);
  assert.equal(button.textContent, 'Pin this view');
  assert.equal(slide(), true);
  camera.position.set(4, 8, 9);
  on['button click']({});
  assert.equal(controls.enabled, false);
  // The glide left in the controls (update moves the camera) is dropped.
  assert.ok(camera.position.distanceTo(new THREE.Vector3(4, 8, 9)) < 1e-6);
  camera.position.set(0, 8, 10);
  pin.fitted(1);
  assert.ok(Math.abs(camera.position.x / camera.position.z - 4 / 9) < 1e-6, 'a new game keeps the view');
});

test('a pinned view comes back the same, and from the other side when the colours change', () => {
  assert.equal(pinnedView('chess'), null);
  const camera = new THREE.PerspectiveCamera();
  const target = new THREE.Vector3(0, 0, 1.4);
  camera.position.set(3, 8, 10);
  const view = viewOf(camera, target, 1, 10);
  keepView('chess', view);
  const again = new THREE.PerspectiveCamera();
  applyView(again, target, 1, 10, pinnedView('chess')!);
  assert.ok(again.position.distanceTo(camera.position) < 1e-6);
  applyView(again, new THREE.Vector3(0, 0, -1.4), -1, 10, pinnedView('chess')!);
  assert.ok(again.position.distanceTo(new THREE.Vector3(-3, 8, -10)) < 1e-6);
  // A screen that needs the camera farther away keeps the angle and the zoom.
  applyView(again, target, 1, 20, pinnedView('chess')!);
  assert.ok(Math.abs(again.position.distanceTo(target) - 2 * camera.position.distanceTo(target)) < 1e-6);
});

test('a broken kept view is no view', () => {
  for (const bad of ['{', '{"turn":1}', '{"turn":1,"tilt":1,"zoom":0}']) {
    keep(viewKey('chess'), bad);
    assert.equal(pinnedView('chess'), null, bad);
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
