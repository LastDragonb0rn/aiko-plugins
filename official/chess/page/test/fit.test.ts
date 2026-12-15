// Emulator QA 2026-12-14 and 2026-12-15 (M67): on a phone held upright the
// board was cut off, on the left in one game and the h file in the other.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { boardFits, fitBoard } from '../fit.ts';

const HALF = 1.35 * 4 + 0.3;
const DEFAULT_DISTANCE = Math.hypot(2.2, 8.6, 11.5 - 1.4);

function framed(aspect: number, side: 1 | -1): THREE.PerspectiveCamera {
  const camera = new THREE.PerspectiveCamera(40, aspect, 0.1, 100);
  camera.position.set(2.2, 8.6, 11.5 * side);
  const target = new THREE.Vector3(0, 0, 1.4 * side);
  fitBoard(camera, target, { half: HALF, minDistance: DEFAULT_DISTANCE, maxDistance: 40, baseFov: 40 });
  return camera;
}

test('the old framing cut a corner off on a phone held upright', () => {
  const camera = new THREE.PerspectiveCamera(40, 1080 / 2400, 0.1, 100);
  camera.position.set(2.2, 8.6, 11.5);
  camera.lookAt(0, 0, 1.4);
  assert.equal(boardFits(camera, HALF), false);
});

for (const [name, aspect] of [
  ['phone upright', 1080 / 2400],
  ['tablet upright', 800 / 1280],
  ['square', 1],
  ['wide screen', 1920 / 1080],
] as const) {
  for (const side of [1, -1] as const) {
    test(`the whole board fits: ${name}, playing ${side > 0 ? 'white' : 'black'}`, () => {
      const camera = framed(aspect, side);
      assert.ok(boardFits(camera, HALF), `fov ${camera.fov}, at ${camera.position.toArray()}`);
      assert.ok(camera.fov <= 70);
    });
  }
}

test('a wide screen keeps the usual view: no farther, no wider lens', () => {
  const camera = framed(1920 / 1080, 1);
  assert.equal(camera.fov, 40);
  assert.ok(Math.abs(camera.position.distanceTo(new THREE.Vector3(0, 0, 1.4)) - DEFAULT_DISTANCE) < 1e-6);
});

test('upright, the camera looks from straight behind, so neither side is favoured', () => {
  const camera = framed(1080 / 2400, 1);
  assert.equal(camera.position.x, 0);
});
