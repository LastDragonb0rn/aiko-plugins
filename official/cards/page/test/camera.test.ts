// N6 (regression 2026-12-19): on a phone held upright the deck and trump card
// at the oval's left edge were cut off by the screen edge. Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { tableDistance } from '../logic.ts';

const RX = 2.2;
const RZ = 1.35;

test('the deck and the trump card are on screen from a phone to a wide PC', () => {
  for (const aspect of [0.45, 0.5, 0.62, 0.75, 1, 1.6, 2.2]) {
    const camera = new THREE.PerspectiveCamera(40, aspect, 0.1, 100);
    const distance = tableDistance(aspect);
    camera.position.set(0, distance * 0.82, distance * 0.62);
    camera.lookAt(0, -0.2, 0.25);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    // The deck and the trump card beside it, to the card's far edge (half a card wide).
    for (const spot of [new THREE.Vector3(-RX * 0.62 - 0.3, 0.08, -RZ * 0.25), new THREE.Vector3(-RX * 0.62 + 0.22 - 0.3, 0.08, -RZ * 0.25)]) {
      const p = spot.clone().project(camera);
      assert.ok(Math.abs(p.x) <= 0.97, `aspect ${aspect}: x ${p.x.toFixed(2)} off screen`);
    }
  }
});
