/**
 * A little player on the board: a round-headed figure made of simple shapes
 * that walks, bends down, lifts a piece over its head, carries it and sets it
 * down. One is her, one is the person.
 */

import * as THREE from 'three';

/** How a player reacts: a hop after a move, a cheer after a capture or a win, a slump after a loss. */
export type Reaction = 'hop' | 'cheer' | 'sad';

const REACTION_S: Record<Reaction, number> = { hop: 0.7, cheer: 1.6, sad: 2.2 };

export interface Look {
  skin: string;
  hair: string;
  top: string;
  bottom: string;
  /** Her twin tails; the person gets short hair. */
  tails: boolean;
}

/**
 * Her look, after her avatar: silver hair turning lavender at the ends, two
 * long braids, fluffy cat ears, light blue eyes, a pale blue jacket with
 * wide sleeves, a brown corset with gold trim, a black bow and a frilled
 * black skirt.
 */
export const AIKO = {
  hairTop: '#e9ecf4',
  hairEnd: '#b79ce6',
  earInner: '#cbb8f0',
  eyes: '#86bfe8',
  skin: '#f6e2d6',
  jacket: '#dde5f3',
  corset: '#a8653f',
  gold: '#d6a843',
  bow: '#16151a',
  skirt: '#1f1d24',
  frill: '#f3e7e1',
  legs: '#2b2731',
  boots: '#6b4128',
};

/** A material whose colour runs from `top` to `bottom` along the shape's height. */
function fade(geometry: THREE.BufferGeometry, top: string, bottom: string): THREE.Mesh {
  geometry.computeBoundingBox();
  const box = geometry.boundingBox!;
  const position = geometry.getAttribute('position');
  const colors = new Float32Array(position.count * 3);
  const a = new THREE.Color(top);
  const b = new THREE.Color(bottom);
  const c = new THREE.Color();
  for (let i = 0; i < position.count; i++) {
    const t = (box.max.y - position.getY(i)) / Math.max(1e-6, box.max.y - box.min.y);
    c.copy(a).lerp(b, Math.min(1, Math.max(0, t * 1.1)));
    colors.set([c.r, c.g, c.b], i * 3);
  }
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  const mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.45 }));
  mesh.castShadow = true;
  return mesh;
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
  private armL!: THREE.Group;
  private armR!: THREE.Group;
  private legL!: THREE.Group;
  private legR!: THREE.Group;
  private readonly hands = new THREE.Group();
  private walkPhase = 0;
  /** 0: arms down; 1: arms up holding a piece over the head. */
  private lift = 0;
  private bend = 0;
  /** 0: upright; 1: leaning into a piece, arms out, pushing it along (checkers). */
  private push = 0;
  /** A short reaction playing now, and how far into it. */
  private mood: { kind: Reaction; t: number } | null = null;

  constructor(look: Look | 'aiko' | { orb: string }) {
    if (typeof look === 'object' && 'orb' in look) {
      this.buildOrb(look.orb);
      this.root.add(this.body);
      return;
    }
    if (look === 'aiko') {
      this.buildAiko();
      this.hands.position.set(0, 0.95, 0);
      this.root.add(this.body);
      return;
    }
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

  /** A character with no body (Jarvis): a glowing orb that floats and lifts pieces without hands. */
  private buildOrb(color: string): void {
    this.orb = new THREE.Group();
    this.orb.position.y = 0.55;
    const glow = new THREE.Color(color);
    const core = new THREE.Mesh(
      new THREE.SphereGeometry(0.17, 32, 24),
      new THREE.MeshStandardMaterial({ color: glow, emissive: glow, emissiveIntensity: 1.6, roughness: 0.2 })
    );
    const halo = new THREE.Mesh(
      new THREE.SphereGeometry(0.25, 32, 24),
      new THREE.MeshBasicMaterial({ color: glow, transparent: true, opacity: 0.18, depthWrite: false })
    );
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(0.27, 0.008, 8, 64),
      new THREE.MeshBasicMaterial({ color: glow, transparent: true, opacity: 0.6 })
    );
    ring.rotation.x = Math.PI / 2;
    this.orb.add(core, halo, ring);
    this.orbRing = ring;
    const light = new THREE.PointLight(glow, 1.2, 2.5);
    this.orb.add(light);
    // No limbs: the pose code moves these empty joints harmlessly.
    this.armL = new THREE.Group();
    this.armR = new THREE.Group();
    this.legL = new THREE.Group();
    this.legR = new THREE.Group();
    this.orb.add(this.hands);
    this.hands.position.set(0, 0.32, 0);
    this.body.add(this.orb);
  }

  private orb: THREE.Group | null = null;
  private orbRing: THREE.Mesh | null = null;
  private floatT = 0;

  /** Her, after her avatar (see AIKO). */
  private buildAiko(): void {
    const A = AIKO;
    const skin = mat(A.skin, 0.5);
    const gold = new THREE.MeshStandardMaterial({ color: A.gold, roughness: 0.3, metalness: 0.6 });
    const add = (parent: THREE.Object3D, mesh: THREE.Mesh, x = 0, y = 0, z = 0) => {
      mesh.position.set(x, y, z);
      mesh.castShadow = true;
      parent.add(mesh);
      return mesh;
    };

    // Legs: dark stockings and brown boots.
    this.legL = limb(0.13, 0.045, mat(A.legs));
    this.legR = limb(0.13, 0.045, mat(A.legs));
    this.legL.position.set(-0.055, 0.24, 0);
    this.legR.position.set(0.055, 0.24, 0);
    for (const leg of [this.legL, this.legR]) {
      const boot = add(leg, new THREE.Mesh(new THREE.CapsuleGeometry(0.055, 0.06, 6, 12), mat(A.boots, 0.4)), 0, -0.2, 0.012);
      boot.scale.set(1, 1, 1.25);
    }

    // Skirt: black, a cream frill under it.
    add(this.body, new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.18, 0.13, 24, 1, true), mat(A.frill, 0.7)), 0, 0.235);
    add(this.body, new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.165, 0.14, 24), mat(A.skirt, 0.5)), 0, 0.26);

    // Jacket, then the corset over it with gold edges and a gold front.
    add(this.body, new THREE.Mesh(new THREE.CapsuleGeometry(0.095, 0.15, 6, 16), mat(A.jacket, 0.65)), 0, 0.39);
    const corset = add(this.body, new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.108, 0.17, 24), mat(A.corset, 0.45)), 0, 0.36);
    corset.scale.z = 0.92;
    for (const y of [0.275, 0.445]) {
      const edge = add(this.body, new THREE.Mesh(new THREE.TorusGeometry(0.108, 0.008, 6, 28), gold), 0, y);
      edge.rotation.x = Math.PI / 2;
      edge.scale.y = 0.92;
    }
    add(this.body, new THREE.Mesh(new THREE.BoxGeometry(0.022, 0.17, 0.01), gold), 0, 0.36, 0.1);
    for (const y of [0.31, 0.35, 0.39, 0.43]) add(this.body, new THREE.Mesh(new THREE.SphereGeometry(0.011, 8, 6), gold), 0, y, 0.11);
    // Collar and the black bow.
    add(this.body, new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.055, 0.05, 16), mat(A.jacket)), 0, 0.5);
    for (const side of [-1, 1]) {
      const wing = add(this.body, new THREE.Mesh(new THREE.ConeGeometry(0.03, 0.055, 12), mat(A.bow, 0.4)), side * 0.03, 0.49, 0.045);
      wing.rotation.z = side * Math.PI / 2;
    }
    add(this.body, new THREE.Mesh(new THREE.SphereGeometry(0.013, 8, 6), gold), 0, 0.49, 0.055);

    // Arms in wide pale blue sleeves.
    this.armL = limb(0.12, 0.035, mat(A.jacket, 0.65));
    this.armR = limb(0.12, 0.035, mat(A.jacket, 0.65));
    this.armL.position.set(-0.12, 0.47, 0);
    this.armR.position.set(0.12, 0.47, 0);
    for (const arm of [this.armL, this.armR]) {
      add(arm, new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.075, 0.1, 16, 1, true), mat(A.jacket, 0.65)), 0, -0.17);
      add(arm, new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 8), skin), 0, -0.23);
    }

    // Head: face, eyes, silver-to-lavender hair, braids and cat ears.
    const head = new THREE.Group();
    head.position.y = 0.69;
    add(head, new THREE.Mesh(new THREE.SphereGeometry(0.165, 32, 24), skin));
    for (const x of [-0.058, 0.058]) {
      const white = add(head, new THREE.Mesh(new THREE.SphereGeometry(0.03, 16, 12), mat('#ffffff', 0.3)), x, -0.015, 0.142);
      white.scale.set(0.95, 1.25, 0.45);
      const iris = add(head, new THREE.Mesh(new THREE.SphereGeometry(0.024, 16, 12), mat(A.eyes, 0.25)), x, -0.017, 0.151);
      iris.scale.set(0.9, 1.25, 0.4);
      const pupil = add(head, new THREE.Mesh(new THREE.SphereGeometry(0.011, 10, 8), mat('#2b3a55', 0.2)), x, -0.02, 0.158);
      pupil.scale.set(1, 1.3, 0.4);
      add(head, new THREE.Mesh(new THREE.SphereGeometry(0.006, 8, 6), new THREE.MeshBasicMaterial({ color: '#ffffff' })), x + 0.008, -0.002, 0.162);
    }
    const blush = new THREE.MeshBasicMaterial({ color: '#f2a7a7', transparent: true, opacity: 0.45 });
    for (const x of [-0.095, 0.095]) {
      const cheek = add(head, new THREE.Mesh(new THREE.CircleGeometry(0.02, 16), blush), x, -0.06, 0.135);
      cheek.rotation.y = x > 0 ? 0.6 : -0.6;
      cheek.castShadow = false;
    }
    const cap = add(head, fade(new THREE.SphereGeometry(0.176, 32, 24, 0, Math.PI * 2, 0, Math.PI * 0.5), A.hairTop, A.hairTop), 0, 0.012, -0.01);
    cap.rotation.x = -0.55;
    // Soft bangs over the forehead, longer at the sides.
    for (const [x, len, tilt] of [[-0.11, 0.085, 0.45], [-0.06, 0.07, 0.2], [0, 0.075, 0], [0.06, 0.07, -0.2], [0.11, 0.085, -0.45]] as const) {
      const lock = add(head, fade(new THREE.SphereGeometry(1, 12, 10), A.hairTop, A.hairTop), x, 0.075 - len * 0.35, 0.128 - Math.abs(x) * 0.25);
      lock.scale.set(0.034, len, 0.022);
      lock.rotation.set(-0.35, 0, tilt);
    }
    // Long side locks and the back of the hair, fading to lavender.
    for (const side of [-1, 1]) {
      const lock = add(head, fade(new THREE.CapsuleGeometry(0.04, 0.26, 6, 12), A.hairTop, A.hairEnd), side * 0.145, -0.15, 0.03);
      lock.rotation.z = side * 0.12;
    }
    const back = add(head, fade(new THREE.CapsuleGeometry(0.15, 0.18, 8, 20), A.hairTop, A.hairEnd), 0, -0.1, -0.06);
    back.scale.z = 0.75;
    // Two braids down the back.
    for (const side of [-1, 1]) {
      for (let i = 0; i < 5; i++) {
        const t = i / 4;
        const color = new THREE.Color(A.hairTop).lerp(new THREE.Color(A.hairEnd), 0.45 + t * 0.55);
        add(head, new THREE.Mesh(new THREE.SphereGeometry(0.045 - i * 0.004, 12, 10), mat(`#${color.getHexString()}`, 0.45)),
          side * (0.11 - t * 0.02), -0.27 - i * 0.065, -0.1 + t * 0.01);
      }
    }
    // Fluffy cat ears, white with lavender inside.
    for (const side of [-1, 1]) {
      const ear = new THREE.Group();
      ear.position.set(side * 0.11, 0.12, -0.02);
      ear.rotation.set(-0.15, 0, -side * 0.4);
      const outer = add(ear, fade(new THREE.ConeGeometry(0.075, 0.12, 20), '#ffffff', '#dcd8f0'), 0, 0.05);
      outer.scale.z = 0.55;
      const inner = add(ear, new THREE.Mesh(new THREE.ConeGeometry(0.048, 0.08, 16), mat(A.earInner, 0.7)), 0, 0.04, 0.02);
      inner.scale.z = 0.4;
      // Fluffy fur at the base.
      for (const dx of [-0.04, 0, 0.04]) {
        const fur = add(ear, new THREE.Mesh(new THREE.SphereGeometry(0.026, 10, 8), mat('#f4f5fa', 0.9)), dx, 0.0, 0.025);
        fur.scale.z = 0.6;
      }
      head.add(ear);
    }

    this.body.add(this.legL, this.legR, this.armL, this.armR, head, this.hands);
  }

  /** Where a carried piece sits: over the head, between the hands. */
  get carrySpot(): THREE.Group {
    return this.hands;
  }

  /** Play a reaction; it ends by itself. */
  react(kind: Reaction): void {
    this.mood = { kind, t: 0 };
  }

  /** Advance the pose: `speed` is how fast it walks now (0 standing), `push` leans in to push a piece. */
  update(dt: number, speed: number, lift: number, bend: number, push = 0): void {
    this.lift += (lift - this.lift) * Math.min(1, dt * 8);
    this.bend += (bend - this.bend) * Math.min(1, dt * 8);
    this.push += (push - this.push) * Math.min(1, dt * 8);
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
    // Pushing: arms reach forward and down to the piece, the body leans into it.
    if (this.push > 0.001) {
      const reach = -Math.PI * 0.62 * this.push;
      this.armL.rotation.x = this.armL.rotation.x * (1 - this.push) + reach;
      this.armR.rotation.x = this.armR.rotation.x * (1 - this.push) + reach;
      this.armL.rotation.z *= 1 - this.push;
      this.armR.rotation.z *= 1 - this.push;
    }
    this.body.position.y = Math.abs(Math.sin(this.walkPhase)) * 0.03 * Math.min(1, speed);
    this.body.rotation.x = this.bend * 0.5 + this.push * 0.45;
    this.body.rotation.z = 0;
    if (this.mood) {
      const { kind } = this.mood;
      const t = (this.mood.t += dt);
      const left = 1 - t / REACTION_S[kind];
      if (left <= 0) this.mood = null;
      else if (kind === 'sad') {
        // Head hangs, arms droop, a slow sway.
        this.body.rotation.x = 0.35 * Math.min(1, t * 3) * Math.min(1, left * 4);
        this.body.rotation.z = Math.sin(t * 3) * 0.05;
      } else {
        // Jumps with both arms up; a cheer jumps three times and waves.
        const jumps = kind === 'hop' ? 1 : 3;
        const phase = (t / REACTION_S[kind]) * jumps;
        this.body.position.y += Math.abs(Math.sin(phase * Math.PI)) * (kind === 'hop' ? 0.08 : 0.14);
        const wave = kind === 'cheer' ? Math.sin(t * 16) * 0.3 : 0;
        const raise = -Math.PI * 0.85 * Math.min(1, t * 6) * Math.min(1, left * 5);
        this.armL.rotation.x = raise;
        this.armR.rotation.x = raise;
        this.armL.rotation.z = 0.4 + wave;
        this.armR.rotation.z = -0.4 - wave;
      }
    }
    if (this.orb) {
      // Floats and bobs, dips to pick up, spins its ring when pleased, sinks when sad.
      this.floatT += dt;
      const mood = this.mood;
      const sad = mood?.kind === 'sad' ? Math.min(1, mood.t * 2) : 0;
      this.orb.position.y = 0.55 + Math.sin(this.floatT * 2.2) * 0.04 - this.bend * 0.25 + this.lift * 0.1 - sad * 0.2;
      this.body.rotation.x = 0;
      if (this.orbRing) {
        const spin = mood && mood.kind !== 'sad' ? 14 : 1.5;
        this.orbRing.rotation.z += dt * spin;
        this.orbRing.rotation.x = Math.PI / 2 + Math.sin(this.floatT) * 0.25;
      }
    }
  }

  /** Turn smoothly to look at a point on the board. */
  face(x: number, z: number, dt: number): void {
    const want = Math.atan2(x - this.root.position.x, z - this.root.position.z);
    let delta = want - this.root.rotation.y;
    delta = Math.atan2(Math.sin(delta), Math.cos(delta));
    this.root.rotation.y += delta * Math.min(1, dt * 10);
  }
}
