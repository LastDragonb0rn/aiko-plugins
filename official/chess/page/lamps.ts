/**
 * The board's lights in three.js, set from `lightPlan` (lights.ts, case
 * M168). Shared with the checkers board.
 */

import * as THREE from 'three';

import { lightPlan } from './lights';

/**
 * Add the lights to `scene`; returns how to set them for the side the person
 * looks from (1: white's, -1: black's), in the theme's key (`ground`). Its
 * `turn` swings them round the board along with the camera: left standing, the
 * light from the far side shone off a turned board as a white glare over half
 * of it (CH14).
 */
export function addLights(
  scene: THREE.Scene,
  renderer: THREE.WebGLRenderer,
  ground: () => string,
  mobile: boolean,
): { (side: number): void; turn(angle: number): void } {
  const sky = new THREE.HemisphereLight();
  const sun = new THREE.DirectionalLight();
  sun.castShadow = true;
  Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 40 });
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.02;
  const fill = new THREE.DirectionalLight();
  const rim = new THREE.DirectionalLight();
  const rig = new THREE.Group();
  rig.add(sun, fill, rim);
  scene.add(sky, rig);
  const set = (side: number) => {
    const plan = lightPlan(ground(), side, mobile);
    renderer.toneMappingExposure = plan.exposure;
    sky.color.set(plan.hemisphere.sky);
    sky.groundColor.set(plan.hemisphere.ground);
    sky.intensity = plan.hemisphere.intensity;
    for (const [light, lamp] of [[sun, plan.key], [fill, plan.fill], [rim, plan.rim]] as const) {
      light.color.set(lamp.color);
      light.intensity = lamp.intensity;
      light.position.set(...lamp.position);
    }
    if (sun.shadow.mapSize.x !== plan.shadow.mapSize) {
      sun.shadow.mapSize.set(plan.shadow.mapSize, plan.shadow.mapSize);
      sun.shadow.map?.dispose();
      sun.shadow.map = null;
    }
    sun.shadow.radius = plan.shadow.radius;
    sun.shadow.intensity = plan.shadow.intensity;
  };
  return Object.assign(set, { turn: (angle: number) => void (rig.rotation.y = angle) });
}
