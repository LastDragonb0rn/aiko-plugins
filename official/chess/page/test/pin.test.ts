// Owner, 2026-12-22 (CH12): a tap on a square turned the 3D board a little.
// The view is pinned unless the person asks to turn it, and a pinned view stays.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import * as THREE from 'three';
import { applyView, edges, keepView, pinnedView, turned, viewOf, viewKey, pinBoard } from '../pin.ts';
import { fitBoard } from '../fit.ts';
import { keep } from '../../../_table/store.ts';

for (const game of ['chess', 'checkers']) {
  const main = readFileSync(new URL(`../../../${game}/page/main.ts`, import.meta.url), 'utf8');
  const html = readFileSync(new URL(`../../../${game}/page/index.html`, import.meta.url), 'utf8');
  test(`${game}: the 3D board is pinned with its own button, hidden on the flat board`, () => {
    assert.match(main, new RegExp(`pinBoard\\(\\{\\s+game: '${game}'`));
    assert.match(main, /controls\.update\(\);\s+pin\.frame\(\);\s+renderer\.render/);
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
  const canvas = { ...element('canvas'), getBoundingClientRect: () => ({ top: 0, height: 0 }) };
  const controls = { enabled: true, enableDamping: true, maxDistance: 30, target: new THREE.Vector3(), update: () => void (camera.position.x += 5) };
  const pin = pinBoard({ game: 'test', camera, controls, canvas: canvas, button, half: 5.7, fog: new THREE.Fog(0, 22, 46), light() {}, text: (key) => key });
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
  const turn = () => viewOf(camera, controls.target, 1, 1).turn;
  assert.ok(Math.abs(turn() - Math.atan2(4, 9)) < 1e-6);
  camera.position.set(0, 8, 10);
  controls.target.set(0, 0, 0);
  pin.fitted(1);
  assert.ok(Math.abs(turn() - Math.atan2(4, 9)) < 1e-6, 'a new game keeps the view');
});

const HALF = 5.7;
const frame = { half: HALF, wide: 0.94, mid: 0, low: -0.94 };
/** The page's own camera, as `fitCamera` in main.ts sets it. */
function fitted(aspect: number, side: number) {
  const camera = new THREE.PerspectiveCamera(42, aspect, 0.1, 200);
  const target = new THREE.Vector3(0, 0, 1.4 * side);
  camera.position.set(2.2, 8.6, 11.5 * side);
  fitBoard(camera, target, { half: HALF, minDistance: 13.5, maxDistance: 60, baseFov: 42 });
  camera.lookAt(target);
  return { camera, target };
}

// Tester 2026-12-23 (CH12, chess 2.1.0, phone): a view pinned for the first
// time came back straight in the next game. The render loop calls `frame()`
// while the board turns, which moved the "last placed" view along with the
// camera, so «Pin this view» saw nothing changed and kept nothing.
test('CH12: the first pinned view is kept, with the render loop running while it turns', () => {
  for (const side of [1, -1]) {
    const game = `first-pin-${side}`;
    const { camera, target } = fitted(412 / 915, side);
    const on: Record<string, () => void> = {};
    const button = { setAttribute() {}, addEventListener: (_: string, run: () => void) => void (on.click = run) } as any;
    const canvas = { addEventListener() {}, getBoundingClientRect: () => ({ top: 0, left: 0, width: 400, height: 0 }) } as any;
    const controls = { enabled: true, enableDamping: true, maxDistance: 30, target, update() {} };
    const pin = pinBoard({ game, camera, controls, canvas, button, half: HALF, fog: new THREE.Fog(0, 22, 46), light() {}, text: (key) => key });
    pin.fitted(side);
    assert.equal(pinnedView(game), null);
    on.click!();
    // A drag turns the board a little at a time, and every frame is drawn.
    for (let step = 0; step < 6; step++) {
      const arm = camera.position.clone().sub(target).applyAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 36);
      camera.position.copy(target).add(arm);
      camera.lookAt(target);
      pin.frame();
    }
    on.click!();
    const kept = pinnedView(game);
    assert.ok(kept, `side ${side}: the view is kept`);
    assert.ok(Math.abs(Math.abs(kept.turn) - Math.PI / 6) < 1e-3, `side ${side}: turned ${kept.turn}`);
    // The next game, with the other colour: the same view from the person's side.
    const next = fitted(412 / 915, -side);
    const again = pinBoard({ game, camera: next.camera, controls: { ...controls, target: next.target }, canvas, button, half: HALF, fog: new THREE.Fog(0, 22, 46), light() {}, text: (key) => key });
    again.fitted(-side);
    const shown = viewOf(next.camera, next.target, -side, 1);
    assert.ok(Math.abs(shown.turn - kept.turn) < 1e-6, `side ${side}: a new game shows the pinned view`);
  }
});

test('a pinned view comes back the same, and from the other side when the colours change', () => {
  assert.equal(pinnedView('chess'), null);
  const view = { turn: 0.4, tilt: 0.8, zoom: 0.9 };
  keepView('chess', view);
  const camera = new THREE.PerspectiveCamera(42, 1);
  const target = new THREE.Vector3();
  const fit = applyView(camera, target, 1, pinnedView('chess')!, frame);
  const back = viewOf(camera, target, 1, fit);
  for (const key of ['turn', 'tilt', 'zoom'] as const) assert.ok(Math.abs(back[key] - view[key]) < 1e-6, key);
  const other = new THREE.PerspectiveCamera(42, 1);
  applyView(other, new THREE.Vector3(), -1, pinnedView('chess')!, frame);
  assert.ok(other.position.distanceTo(new THREE.Vector3(-camera.position.x, camera.position.y, -camera.position.z)) < 1e-6);
});

test('CH13: a board turned any way stays whole and in the middle of the screen', () => {
  for (const [name, aspect] of [['phone', 412 / 915], ['tablet', 800 / 1280], ['PC', 1600 / 900]] as const) {
    for (const side of [1, -1]) {
      const { camera, target } = fitted(aspect, side);
      const on: Record<string, () => void> = {};
      const button = { setAttribute() {}, addEventListener: (_: string, run: () => void) => void (on.click = run) } as any;
      const canvas = { addEventListener() {}, getBoundingClientRect: () => ({ top: 0, left: 0, width: 400, height: 0 }) } as any;
      let lit = 0;
      const controls = { enabled: true, enableDamping: true, maxDistance: 30, target, update() {} };
      const fog = new THREE.Fog(0, 22, 46);
      const pin = pinBoard({ game: `turn-${name}-${side}`, camera, controls, canvas, button, half: HALF, fog, light: (angle) => void (lit = angle), text: (key) => key });
      const before = camera.position.clone();
      pin.fitted(side);
      assert.ok(camera.position.equals(before), 'the straight board is left as it was');
      const seen = () => fog.near - camera.position.distanceTo(target);
      const clear = seen();
      assert.ok(clear >= -8.01, `${name}: the haze hides the straight board`);
      let last = edges(camera, HALF);
      on.click!();
      for (let degrees = 5; degrees <= 360; degrees += 5) {
        // What the controls do to the camera: around the target, at the same distance.
        const arm = camera.position.clone().sub(target).applyAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 36);
        camera.position.copy(target).add(arm);
        camera.lookAt(target);
        pin.frame();
        const now = edges(camera, HALF);
        const where = `${name}, side ${side}, ${degrees} degrees: ${JSON.stringify(now)}`;
        assert.ok(now.left >= -0.95 && now.right <= 0.95 && now.high <= 0.95, where);
        const away = Math.abs(((degrees + 180) % 360) - 180);
        if (away >= 30) {
          assert.ok(now.low >= -0.96, where);
          assert.ok(now.left >= -0.89 && now.right <= 0.89, `cramped at the sides: ${where}`);
        }
        // The lights go round with the camera, so no angle meets their glare (CH14).
        assert.ok(Math.abs(Math.sin((lit - (degrees * Math.PI) / 180) / 2)) < 1e-6, `the light stayed behind at ${where}`);
        assert.ok(Math.abs(now.low - last.low) < 0.12 && Math.abs(now.right - last.right) < 0.15, `a jump at ${where}`);
        assert.ok(seen() >= clear - 0.01, `the haze hides it at ${where}`);
        last = now;
        assert.ok(Math.abs(now.left + now.right) < 0.03, where);
      }
    }
  }
});

test('CH14: a board seen from low down stands in the middle, not at the top', () => {
  for (const [name, aspect] of [['phone', 412 / 915], ['tablet', 800 / 1280]] as const) {
    for (const turn of [0, 0.8, 1.57]) {
      const camera = new THREE.PerspectiveCamera(42, aspect, 0.1, 200);
      applyView(camera, new THREE.Vector3(), 1, { turn, tilt: Math.PI * 0.44, zoom: 1 }, frame);
      const now = edges(camera, HALF);
      assert.ok(Math.abs(now.low + now.high) < 0.03 && Math.abs(now.left + now.right) < 0.03, `${name}, ${turn}: ${JSON.stringify(now)}`);
    }
  }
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
