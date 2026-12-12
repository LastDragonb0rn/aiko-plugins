/**
 * A little player on the board: a round-headed figure made of simple shapes
 * that walks, bends down, lifts a piece over its head, carries it and sets it
 * down. One is her, one is the person.
 */

import * as THREE from 'three';

export interface Look {
  skin: string;
  hair: string;
  top: string;
  bottom: string;
  /** Her twin tails; the person gets short hair. */
  tails: boolean;
}

const mat = (color: string, roughness = 0.6) => new THREE.MeshStandardMaterial({ color, roughness });

function limb(length: number, radius: number, material: THREE.Material): THREE.Group {
  // Pivot at the top, so it swings from the shoulder or the hip.
  const pivot = new THREE.Group();
  const mesh = new THREE.Mesh(new THREE.CapsuleGeometry(radius, length, 6, 12), material);
  mesh.position.y = -length / 2 - radius / 2;
  mesh.castShadow = true;
  pivot.add(mesh);
  return pivot;
}

export class Player {
  readonly root = new THREE.Group();
  private readonly body = new THREE.Group();
  private readonly armL: THREE.Group;
  private readonly armR: THREE.Group;
  private readonly legL: THREE.Group;
  private readonly legR: THREE.Group;
  private readonly hands = new THREE.Group();
  private walkPhase = 0;
  /** 0: arms down; 1: arms up holding a piece over the head. */
  private lift = 0;
  private bend = 0;

  constructor(look: Look) {
    const skin = mat(look.skin, 0.5);
    const hair = mat(look.hair, 0.45);
    const top = mat(look.top);
    const bottom = mat(look.bottom);

    this.legL = limb(0.14, 0.055, bottom);
    this.legR = limb(0.14, 0.055, bottom);
    this.legL.position.set(-0.06, 0.24, 0);
    this.legR.position.set(0.06, 0.24, 0);

    const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.11, 0.14, 6, 16), top);
    torso.position.y = 0.34;
    torso.castShadow = true;
    // A skirt or the hem of a hoodie.
    const hem = new THREE.Mesh(new THREE.ConeGeometry(0.15, 0.12, 20, 1, true), top);
    hem.position.y = 0.26;

    this.armL = limb(0.13, 0.04, top);
    this.armR = limb(0.13, 0.04, top);
    this.armL.position.set(-0.15, 0.44, 0);
    this.armR.position.set(0.15, 0.44, 0);
    for (const arm of [this.armL, this.armR]) {
      const hand = new THREE.Mesh(new THREE.SphereGeometry(0.04, 12, 8), skin);
      hand.position.y = -0.22;
      arm.add(hand);
    }

    const head = new THREE.Group();
    head.position.y = 0.66;
    const face = new THREE.Mesh(new THREE.SphereGeometry(0.17, 32, 24), skin);
    face.castShadow = true;
    const cap = new THREE.Mesh(new THREE.SphereGeometry(0.18, 32, 24, 0, Math.PI * 2, 0, Math.PI * 0.55), hair);
    cap.rotation.x = -0.25;
    cap.position.set(0, 0.01, -0.01);
    const eyeMat = mat('#1d1b22', 0.3);
    for (const x of [-0.06, 0.06]) {
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.025, 12, 8), eyeMat);
      eye.scale.set(0.8, 1.2, 0.5);
      eye.position.set(x, -0.01, 0.155);
      head.add(eye);
    }
    head.add(face, cap);
    if (look.tails) {
      for (const side of [-1, 1]) {
        const tail = new THREE.Mesh(new THREE.CapsuleGeometry(0.05, 0.2, 6, 12), hair);
        tail.position.set(side * 0.19, -0.08, -0.04);
        tail.rotation.z = side * 0.35;
        tail.castShadow = true;
        head.add(tail);
      }
    } else {
      const fringe = new THREE.Mesh(new THREE.SphereGeometry(0.12, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.35), hair);
      fringe.position.set(0, 0.06, 0.07);
      fringe.rotation.x = 0.9;
      head.add(fringe);
    }

    this.body.add(this.legL, this.legR, torso, hem, this.armL, this.armR, head, this.hands);
    this.hands.position.set(0, 0.95, 0);
    this.root.add(this.body);
  }

  /** Where a carried piece sits: over the head, between the hands. */
  get carrySpot(): THREE.Group {
    return this.hands;
  }

  /** Advance the pose: `speed` is how fast it walks now (0 standing). */
  update(dt: number, speed: number, lift: number, bend: number): void {
    this.lift += (lift - this.lift) * Math.min(1, dt * 8);
    this.bend += (bend - this.bend) * Math.min(1, dt * 8);
    this.walkPhase += dt * speed * 9;
    const swing = Math.sin(this.walkPhase) * Math.min(1, speed) * 0.7;
    this.legL.rotation.x = swing;
    this.legR.rotation.x = -swing;
    // Arms swing while walking, rise over the head to carry.
    const up = -Math.PI * 0.95 * this.lift;
    this.armL.rotation.x = up + (1 - this.lift) * -swing * 0.8;
    this.armR.rotation.x = up + (1 - this.lift) * swing * 0.8;
    this.armL.rotation.z = this.lift * 0.25;
    this.armR.rotation.z = -this.lift * 0.25;
    this.body.position.y = Math.abs(Math.sin(this.walkPhase)) * 0.03 * Math.min(1, speed);
    this.body.rotation.x = this.bend * 0.5;
  }

  /** Turn smoothly to look at a point on the board. */
  face(x: number, z: number, dt: number): void {
    const want = Math.atan2(x - this.root.position.x, z - this.root.position.z);
    let delta = want - this.root.rotation.y;
    delta = Math.atan2(Math.sin(delta), Math.cos(delta));
    this.root.rotation.y += delta * Math.min(1, dt * 10);
  }
}
