// Framing the board so all of it is on screen, on any shape of screen.
//
// Measuring the board's width at the point the camera aims at was not enough
// on a phone held upright (M67): the camera looks down at a slant and from a
// little to one side, so the near corners come out wider than the middle and
// one side was cut off. Here the board's corners themselves are projected and
// the camera backs off (and at the last widens its lens) until every corner is
// inside the picture.
import * as THREE from 'three';

export interface FitOptions {
  /** Half the width that must show, in world units; the board is centred on 0, 0. */
  half: number;
  /** Where the camera starts from, and the farthest it may go. */
  minDistance: number;
  maxDistance: number;
  baseFov: number;
  maxFov?: number;
  /** How much of the picture's half-width the board may take (room for the edges). */
  margin?: number;
}

/**
 * Whether the board is on screen: every corner within the sides, and the far
 * edge below the top. The near edge may run under the bottom of the picture,
 * as it always has on a wide screen: that is the person's own side, close up.
 */
export function boardFits(camera: THREE.PerspectiveCamera, half: number, margin = 0.94): boolean {
  camera.updateMatrixWorld();
  const toCamera = Math.sign(camera.position.z) || 1;
  const point = new THREE.Vector3();
  for (const x of [-half, half]) {
    for (const z of [-half, half]) {
      point.set(x, 0, z).project(camera);
      if (Math.abs(point.x) > margin || point.z > 1) return false;
      const far = Math.sign(z) !== toCamera;
      if (far && point.y > margin) return false;
    }
  }
  return true;
}

/**
 * Moves `camera` along its line to `target` (and on a tall screen straight
 * behind the board, not off to the side) until the whole board fits.
 */
export function fitBoard(camera: THREE.PerspectiveCamera, target: THREE.Vector3, options: FitOptions): void {
  const { half, minDistance, maxDistance, baseFov, maxFov = 70, margin = 0.94 } = options;
  const offset = camera.position.clone().sub(target);
  // Upright, every bit of width counts: look from straight behind the person's side.
  if (camera.aspect < 1) offset.x = 0;
  camera.fov = baseFov;
  camera.updateProjectionMatrix();
  let length = minDistance;
  for (;;) {
    camera.position.copy(target).add(offset.setLength(length));
    camera.lookAt(target);
    if (boardFits(camera, half, margin) || length >= maxDistance) break;
    length = Math.min(maxDistance, length * 1.05);
  }
  while (!boardFits(camera, half, margin) && camera.fov < maxFov) {
    camera.fov = Math.min(maxFov, camera.fov + 2);
    camera.updateProjectionMatrix();
  }
}
