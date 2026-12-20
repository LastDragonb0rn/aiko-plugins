// N6 (regression 2026-12-19): on a phone held upright the deck and trump card
// at the oval's left edge were cut off by the screen edge. Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { cameraPose } from '../logic.ts';

const RX = 2.2;
const RZ = 1.35;

test('the deck and the trump card are on screen from a phone to a wide PC', () => {
  for (const aspect of [0.45, 0.5, 0.62, 0.75, 1, 1.6, 2.2]) {
    const camera = new THREE.PerspectiveCamera(40, aspect, 0.1, 100);
    const pose = cameraPose(aspect);
    camera.position.set(...pose.at);
    camera.lookAt(...pose.look);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    // The deck and the trump card beside it, to the card's far edge (half a card wide).
    for (const spot of [new THREE.Vector3(-RX * 0.62 - 0.3, 0.08, -RZ * 0.25), new THREE.Vector3(-RX * 0.62 + 0.22 - 0.3, 0.08, -RZ * 0.25)]) {
      const p = spot.clone().project(camera);
      assert.ok(Math.abs(p.x) <= 0.97, `aspect ${aspect}: x ${p.x.toFixed(2)} off screen`);
    }
  }
});

test('the camera looks steeply down (about 65 degrees), so the far cards do not shrink to slivers (6.5.7)', () => {
  for (const aspect of [0.45, 1, 1.6]) {
    const { at, look } = cameraPose(aspect);
    const down = Math.atan2(at[1] - look[1], at[2] - look[2]) * (180 / Math.PI);
    assert.ok(down >= 60 && down <= 70, `aspect ${aspect}: ${down.toFixed(0)} degrees`);
  }
});
