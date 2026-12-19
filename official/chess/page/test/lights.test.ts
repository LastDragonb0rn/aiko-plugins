// NZ, 2026-12-18 (chess 1.4.5, aisuka case M168): "they play in the dark":
// the little players were barely visible. Run: npm test
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { lightPlan, luminance } from '../lights.ts';

// The app's themes (`app/packages/ui/src/styles.css` in aisuka): graphite,
// slate, sage, sand are dark; paper is light.
const DARK = ['#0e0f11', '#0f1216', '#0f1210', '#13110f'];
const LIGHT = ['#f2f2f0', '#e8eaee'];

test('the key light comes from the person’s side, the rim from the far side', () => {
  for (const side of [1, -1]) {
    const plan = lightPlan(DARK[0], side, false);
    assert.ok(Math.sign(plan.key.position[2]) === side, `key on side ${side}`);
    assert.ok(Math.sign(plan.fill.position[2]) === side, `fill on side ${side}`);
    assert.ok(Math.sign(plan.rim.position[2]) === -side, `rim behind on side ${side}`);
    assert.ok(plan.key.position[1] > 6, 'the key light is high, for soft shadows under the figures');
  }
});

test('the scene is brighter than in 1.4.5, and no shadow is black', () => {
  for (const ground of [...DARK, ...LIGHT]) {
    const plan = lightPlan(ground, 1, true);
    // 1.4.5: hemisphere 1.1 over a near-black '#2a2a33', key 2.2, rim 0.6, exposure 1.
    assert.ok(plan.hemisphere.intensity >= 1.5, ground);
    assert.ok(luminance(plan.hemisphere.ground) > 0.08, 'the light from below is the board’s warm bounce');
    assert.ok(plan.key.intensity >= 2.5, ground);
    assert.ok(plan.rim.intensity >= 1, ground);
    assert.ok(plan.exposure > 1, ground);
    assert.ok(plan.shadow.intensity < 0.8 && plan.shadow.radius >= 2, ground);
  }
});

test('a dark theme gets a stronger outline, a light one more soft light', () => {
  for (const dark of DARK) {
    for (const light of LIGHT) {
      const d = lightPlan(dark, 1, false);
      const l = lightPlan(light, 1, false);
      assert.ok(d.rim.intensity > l.rim.intensity, `${dark} vs ${light}`);
      assert.ok(l.hemisphere.intensity > d.hemisphere.intensity, `${dark} vs ${light}`);
    }
  }
  assert.ok(luminance('#f2f2f0') > 0.8 && luminance('#0e0f11') < 0.01);
  assert.equal(luminance('not a colour'), 0);
  assert.equal(luminance('#fff'), 1);
});

test('a tablet or phone draws less: a smaller shadow map and fewer pixels', () => {
  const mobile = lightPlan(DARK[0], 1, true);
  const desktop = lightPlan(DARK[0], 1, false);
  assert.ok(mobile.shadow.mapSize <= 1024 && mobile.pixelRatio <= 1.5);
  assert.ok(desktop.shadow.mapSize >= mobile.shadow.mapSize);
});

test('the board uses the plan, follows the person’s side and skips the removed soft shadow map', () => {
  for (const page of ['../main.ts', '../../../checkers/page/main.ts']) {
    const main = readFileSync(new URL(page, import.meta.url), 'utf8');
    assert.match(main, /lightPlan\(/, page);
    assert.match(main, /applyLights\(/, page);
    // three r186 dropped PCFSoftShadowMap (it warns and falls back): PCF with a radius.
    assert.doesNotMatch(main, /THREE\.PCFSoftShadowMap/, page);
  }
});

// Emulator check, chess 1.6.1 (M168): in the light theme the board still
// looked dim. It was lit less than in a dark theme (exposure 1.1 against
// 1.2), and beside a near-white page that read as grey.
test('a light theme lights the board more than a dark one, short of burning the white pieces', () => {
  const total = (p: ReturnType<typeof lightPlan>) => (p.hemisphere.intensity + p.key.intensity + p.fill.intensity) * p.exposure;
  for (const side of [1, -1]) {
    for (const dark of DARK) {
      for (const light of LIGHT) {
        const d = lightPlan(dark, side, true);
        const l = lightPlan(light, side, true);
        assert.ok(l.exposure >= d.exposure + 0.2, `exposure ${light} vs ${dark}`);
        assert.ok(total(l) >= total(d) * 1.3, `light ${light} vs ${dark}`);
        assert.ok(l.exposure <= 1.8, 'ACES keeps the ivory shaded up to here');
      }
    }
  }
});
