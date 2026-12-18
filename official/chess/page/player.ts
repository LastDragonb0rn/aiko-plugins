/**
 * The little players on the board: walk, bend down, lift a piece onto the
 * head, carry it and set it down, push a piece along (checkers), hop, cheer
 * and slump.
 *
 * Her figure is her own VRM, the avatar the app shows, shrunk to a figurine
 * with a big head (`wear`), so any VRM a person loads plays on the board.
 * Until it has loaded, and on an app too old to hand it over, she is a
 * built anime chibi figure after her default avatar. The person is a chibi
 * figure in the same style. A character with no body (Jarvis) is a floating
 * orb.
 */

import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import type { VRM, VRMHumanBoneName } from '@pixiv/three-vrm';

/** How a player reacts: a hop after a move, a cheer after a capture or a win, a slump after a loss. */
export type Reaction = 'hop' | 'cheer' | 'sad';

const REACTION_S: Record<Reaction, number> = { hop: 0.7, cheer: 1.6, sad: 2.2 };

/** A built chibi figure's colours. */
export interface Look {
  kind: 'aiko' | 'person';
  skin: string;
  hair: string;
  /** Hair tips (her silver hair turns lavender toward the ends). */
  hairEnd: string;
  eyes: string;
  top: string;
  /** Her corset; the strings of his hoodie. */
  top2: string;
  bottom: string;
  shoes: string;
  /** Her gold trim; the hoodie's pocket. */
  accent: string;
}

/**
 * Her default avatar as a figure: silver hair turning lavender at the ends,
 * long side locks and two braids, fluffy cat ears, light blue eyes, a pale
 * blue jacket, a brown corset with gold trim, a black bow, a black skirt with
 * a cream frill, brown boots.
 */
export const AIKO: Look = {
  kind: 'aiko', skin: '#f8e4d8', hair: '#eef0f8', hairEnd: '#b59ae8', eyes: '#5fa8e0',
  top: '#dfe8f6', top2: '#a8653f', bottom: '#201e26', shoes: '#6b4128', accent: '#d6a843',
};

/** The person: short dark hair, a blue hoodie, dark jeans, white sneakers. */
export const PERSON: Look = {
  kind: 'person', skin: '#ecc8ac', hair: '#2e2620', hairEnd: '#2e2620', eyes: '#6b4a32',
  top: '#4f6fa8', top2: '#e8ecf2', bottom: '#2a2f3c', shoes: '#f2f2f2', accent: '#41598c',
};

/** How tall a figure is before the board scales it: the chibi's head top, and a worn VRM's. */
const FIGURE_HEIGHT = 0.86;
/** A worn VRM: how much bigger its head and hands get, and how much shorter its legs. */
const CHIBI_HEAD = 2.2;
const CHIBI_HANDS = 1.3;
const CHIBI_LEGS = 0.72;
/** The least drag on a worn VRM's hair and skirt springs (0: none, 1: no swing). */
const SPRING_DRAG = 0.5;

// ---- toon look ------------------------------------------------------------------

/** Three flat tones of light, like a cel-shaded figure. */
const RAMP = (() => {
  const ramp = new THREE.DataTexture(new Uint8Array([90, 90, 90, 255, 175, 175, 175, 255, 255, 255, 255, 255]), 3, 1);
  ramp.minFilter = ramp.magFilter = THREE.NearestFilter;
  ramp.needsUpdate = true;
  return ramp;
})();
const toon = (color: string) => new THREE.MeshToonMaterial({ color, gradientMap: RAMP });
const OUTLINE = new THREE.MeshBasicMaterial({ color: '#1b1720', side: THREE.BackSide });

/** A dark shell just outside a mesh, drawn from the back: a cartoon outline that reads on a dark board. */
function outline(mesh: THREE.Mesh, thickness = 0.006): THREE.Mesh {
  const geometry = mesh.geometry.clone();
  geometry.computeVertexNormals();
  const p = geometry.getAttribute('position');
  const n = geometry.getAttribute('normal');
  const s = mesh.scale;
  for (let i = 0; i < p.count; i++) {
    p.setXYZ(i, p.getX(i) + (n.getX(i) * thickness) / s.x, p.getY(i) + (n.getY(i) * thickness) / s.y, p.getZ(i) + (n.getZ(i) * thickness) / s.z);
  }
  const shell = new THREE.Mesh(geometry, OUTLINE);
  shell.position.copy(mesh.position);
  shell.rotation.copy(mesh.rotation);
  shell.scale.copy(mesh.scale);
  return shell;
}

/** An anime eye drawn on a canvas: lash line, iris darker at the top, pupil, two glints. */
function eyeTexture(iris: string): THREE.Texture {
  const canvas = document.createElement('canvas');
  canvas.width = 96;
  canvas.height = 128;
  const g = canvas.getContext('2d')!;
  g.fillStyle = '#ffffff';
  g.beginPath(); g.ellipse(48, 70, 40, 52, 0, 0, Math.PI * 2); g.fill();
  const shade = g.createLinearGradient(0, 24, 0, 118);
  shade.addColorStop(0, '#1c1a2a'); shade.addColorStop(0.45, iris); shade.addColorStop(1, '#ffffff');
  g.fillStyle = shade;
  g.beginPath(); g.ellipse(48, 74, 31, 44, 0, 0, Math.PI * 2); g.fill();
  g.fillStyle = '#15121c';
  g.beginPath(); g.ellipse(48, 74, 13, 20, 0, 0, Math.PI * 2); g.fill();
  g.fillStyle = '#ffffff';
  g.beginPath(); g.ellipse(34, 54, 10, 13, -0.4, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.arc(60, 96, 5, 0, Math.PI * 2); g.fill();
  g.strokeStyle = '#221c28'; g.lineWidth = 11; g.lineCap = 'round';
  g.beginPath(); g.ellipse(48, 72, 42, 54, 0, Math.PI * 1.08, Math.PI * 1.92); g.stroke();
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

// ---- a worn VRM -------------------------------------------------------------------

/** Read a VRM file (VRM 1.0 or 0.x) into a model ready to pose. */
async function readVrm(model: ArrayBuffer): Promise<VRM> {
  const loader = new GLTFLoader();
  loader.register((parser) => new VRMLoaderPlugin(parser));
  const gltf = await loader.parseAsync(model, '');
  const vrm = gltf.userData.vrm as VRM | undefined;
  if (!vrm) throw new Error('not a VRM file');
  // Lighter to draw on a tablet: drop unused vertices, one skeleton for all meshes.
  VRMUtils.removeUnnecessaryVertices(gltf.scene);
  VRMUtils.combineSkeletons(gltf.scene);
  VRMUtils.rotateVRM0(vrm);
  vrm.scene.traverse((object) => {
    if ((object as THREE.Mesh).isMesh) {
      object.castShadow = true;
      // Skinned bounds do not follow the shrunk bones; never cull her away.
      object.frustumCulled = false;
    }
  });
  return vrm;
}

/** Chibi proportions on the raw bones (the normalized ones carry only rotation), then `height` tall. */
function shrink(vrm: VRM, height: number): void {
  const bones = vrm.humanoid;
  bones.getRawBoneNode('head')?.scale.setScalar(CHIBI_HEAD);
  for (const hand of ['leftHand', 'rightHand'] as const) bones.getRawBoneNode(hand)?.scale.setScalar(CHIBI_HANDS);
  for (const leg of ['leftUpperLeg', 'rightUpperLeg', 'leftLowerLeg', 'rightLowerLeg'] as const) {
    bones.getRawBoneNode(leg)?.scale.set(1.1, CHIBI_LEGS, 1.1);
  }
  vrm.scene.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(vrm.scene);
  const scale = height / Math.max(1e-6, box.max.y - box.min.y);
  vrm.scene.scale.setScalar(scale);
  vrm.scene.position.y = -box.min.y * scale;
}

const qa = new THREE.Quaternion();
const qb = new THREE.Quaternion();
const X = new THREE.Vector3(1, 0, 0);
const Z = new THREE.Vector3(0, 0, 1);

/**
 * Turn a VRM arm like a built figure's arm: from the T pose down along the
 * side (`down`), then the figure's own turn out (`z`) and swing forward
 * (`x`), in the order of an Euler 'XYZ' on the figure's shoulder.
 */
function armPose(bone: THREE.Object3D, down: number, x: number, z: number): void {
  bone.quaternion.setFromAxisAngle(X, x).multiply(qa.setFromAxisAngle(Z, z)).multiply(qb.setFromAxisAngle(Z, down));
}

// ---- the player -------------------------------------------------------------------

export class Player {
  readonly root = new THREE.Group();
  private readonly body = new THREE.Group();
  /** The built figure; hidden once a VRM is worn. */
  private readonly figure = new THREE.Group();
  private armL = new THREE.Group();
  private armR = new THREE.Group();
  private legL = new THREE.Group();
  private legR = new THREE.Group();
  private readonly hands = new THREE.Group();
  private vrm: VRM | null = null;
  private walkPhase = 0;
  /** 0: arms down; 1: arms up, a piece on the head. */
  private lift = 0;
  private bend = 0;
  /** 0: upright; 1: leaning into a piece, arms out, pushing it along (checkers). */
  private push = 0;
  /** A short reaction playing now, and how far into it. */
  private mood: { kind: Reaction; t: number } | null = null;
  private blinkIn = 2;
  private orb: THREE.Group | null = null;
  private orbRing: THREE.Mesh | null = null;
  private floatT = 0;

  constructor(look: Look | { orb: string }) {
    this.root.add(this.body);
    if ('orb' in look) {
      this.buildOrb(look.orb);
      return;
    }
    this.buildChibi(look);
    this.body.add(this.figure);
    // The piece rides on the head, both hands up steadying it.
    this.hands.position.set(0, FIGURE_HEIGHT - 0.06, 0);
    this.body.add(this.hands);
  }

  /** Where a carried piece sits: on top of the head. */
  get carrySpot(): THREE.Group {
    return this.hands;
  }

  /** Whether the figure is a worn VRM now. */
  get wearing(): boolean {
    return this.vrm !== null;
  }

  /**
   * Become the character's own VRM: shrunk, big-headed, posed like the built
   * figure. A file that will not load leaves the built figure; an orb never
   * wears one.
   */
  async wear(model: ArrayBuffer): Promise<void> {
    if (this.orb) return;
    const vrm = await readVrm(model);
    shrink(vrm, FIGURE_HEIGHT);
    this.figure.visible = false;
    this.body.add(vrm.scene);
    this.vrm = vrm;
    this.hands.position.y = FIGURE_HEIGHT - 0.04;
    this.update(0, 0, this.lift, this.bend, this.push);
    // She walks two of her heights a second and turns on the spot: hair and
    // skirt springs that felt that in world space would stream out sideways.
    // They swing in her own space instead (her steps, bends and hops still
    // move them), and a little heavier.
    for (const joint of vrm.springBoneManager?.joints ?? []) {
      joint.center = this.root;
      joint.settings.dragForce = Math.max(joint.settings.dragForce, SPRING_DRAG);
    }
    // Start the hair and skirt springs from rest where she stands now.
    this.root.updateMatrixWorld(true);
    vrm.springBoneManager?.setInitState();
    vrm.springBoneManager?.reset();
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
    // Arms swing while walking, rise beside the head to carry.
    const up = -Math.PI * 0.85 * this.lift;
    this.armL.rotation.x = up + (1 - this.lift) * -swing * 0.8;
    this.armR.rotation.x = up + (1 - this.lift) * swing * 0.8;
    this.armL.rotation.z = this.lift * 0.25 - (1 - this.lift) * 0.08;
    this.armR.rotation.z = -this.lift * 0.25 + (1 - this.lift) * 0.08;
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
    if (this.mood) this.playMood(dt);
    if (this.orb) this.floatOrb(dt);
    if (this.vrm) this.poseVrm(this.vrm, dt);
  }

  /** Turn smoothly to look at a point on the board. */
  face(x: number, z: number, dt: number): void {
    const want = Math.atan2(x - this.root.position.x, z - this.root.position.z);
    let delta = want - this.root.rotation.y;
    delta = Math.atan2(Math.sin(delta), Math.cos(delta));
    this.root.rotation.y += delta * Math.min(1, dt * 10);
  }

  private playMood(dt: number): void {
    const mood = this.mood!;
    const t = (mood.t += dt);
    const left = 1 - t / REACTION_S[mood.kind];
    if (left <= 0) {
      this.mood = null;
    } else if (mood.kind === 'sad') {
      // Head hangs, arms droop, a slow sway.
      this.body.rotation.x = 0.35 * Math.min(1, t * 3) * Math.min(1, left * 4);
      this.body.rotation.z = Math.sin(t * 3) * 0.05;
    } else {
      // Jumps with both arms up; a cheer jumps three times and waves.
      const jumps = mood.kind === 'hop' ? 1 : 3;
      const phase = (t / REACTION_S[mood.kind]) * jumps;
      this.body.position.y += Math.abs(Math.sin(phase * Math.PI)) * (mood.kind === 'hop' ? 0.08 : 0.14);
      const wave = mood.kind === 'cheer' ? Math.sin(t * 16) * 0.3 : 0;
      const raise = -Math.PI * 0.85 * Math.min(1, t * 6) * Math.min(1, left * 5);
      this.armL.rotation.x = raise;
      this.armR.rotation.x = raise;
      this.armL.rotation.z = 0.4 + wave;
      this.armR.rotation.z = -0.4 - wave;
    }
  }

  /** The worn VRM follows the built figure's joints, blinks, and smiles or pouts with the game. */
  private poseVrm(vrm: VRM, dt: number): void {
    const bone = (name: VRMHumanBoneName) => vrm.humanoid.getNormalizedBoneNode(name);
    // The built figure's left limbs stand at -x, where a VRM has its right ones.
    const sides = [
      [this.armL, this.legL, 'right', 1.38],
      [this.armR, this.legR, 'left', -1.38],
    ] as const;
    for (const [arm, leg, side, down] of sides) {
      const upperArm = bone(`${side}UpperArm`);
      if (upperArm) armPose(upperArm, down, arm.rotation.x, arm.rotation.z);
      bone(`${side}UpperLeg`)?.rotation.set(leg.rotation.x, 0, 0);
      bone(`${side}LowerLeg`)?.rotation.set(Math.abs(leg.rotation.x) * 0.6, 0, 0);
    }
    const faces = vrm.expressionManager;
    if (faces) {
      const kind = this.mood?.kind;
      faces.setValue('happy', kind === 'cheer' || kind === 'hop' ? 1 : kind === 'sad' ? 0 : 0.3);
      faces.setValue('sad', kind === 'sad' ? 0.8 : 0);
      this.blinkIn -= dt;
      if (this.blinkIn < -0.12) this.blinkIn = 2 + Math.random() * 3;
      faces.setValue('blink', this.blinkIn < 0 ? 1 : 0);
    }
    vrm.update(dt);
  }

  private floatOrb(dt: number): void {
    // Floats and bobs, dips to pick up, spins its ring when pleased, sinks when sad.
    this.floatT += dt;
    const mood = this.mood;
    const sad = mood?.kind === 'sad' ? Math.min(1, mood.t * 2) : 0;
    this.orb!.position.y = 0.55 + Math.sin(this.floatT * 2.2) * 0.04 - this.bend * 0.25 + this.lift * 0.1 - sad * 0.2;
    this.body.rotation.x = 0;
    if (this.orbRing) {
      const spin = mood && mood.kind !== 'sad' ? 14 : 1.5;
      this.orbRing.rotation.z += dt * spin;
      this.orbRing.rotation.x = Math.PI / 2 + Math.sin(this.floatT) * 0.25;
    }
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
    this.orb.add(new THREE.PointLight(glow, 1.2, 2.5));
    // No limbs: the pose code moves the empty joints harmlessly.
    this.orb.add(this.hands);
    this.hands.position.set(0, 0.32, 0);
    this.body.add(this.orb);
  }

  /** A chibi figure: big head, toon shading, a thin outline, drawn anime eyes. */
  private buildChibi(L: Look): void {
    const her = L.kind === 'aiko';
    const put = (parent: THREE.Object3D, mesh: THREE.Mesh, x = 0, y = 0, z = 0, lined = true) => {
      mesh.position.set(x, y, z);
      mesh.castShadow = true;
      parent.add(mesh);
      if (lined) parent.add(outline(mesh));
      return mesh;
    };
    const skin = toon(L.skin);
    const fig = this.figure;

    // Legs and shoes.
    for (const [leg, x] of [[this.legL, -0.055], [this.legR, 0.055]] as const) {
      leg.position.set(x, 0.17, 0);
      put(leg, new THREE.Mesh(new THREE.CapsuleGeometry(0.042, 0.07, 6, 12), toon(her ? '#2b2731' : L.bottom)), 0, -0.07);
      const shoe = put(leg, new THREE.Mesh(new THREE.SphereGeometry(0.055, 16, 12), toon(L.shoes)), 0, -0.14, 0.018);
      shoe.scale.set(1, 0.7, 1.35);
      fig.add(leg);
    }

    // Torso.
    put(fig, new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.11, 0.2, 24), toon(L.top)), 0, 0.29);
    if (her) {
      const skirt = put(fig, new THREE.Mesh(new THREE.ConeGeometry(0.17, 0.15, 24, 1, true), toon(L.bottom)), 0, 0.235);
      (skirt.material as THREE.Material).side = THREE.DoubleSide;
      put(fig, new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.175, 0.02, 24), toon('#f3e7e1')), 0, 0.158, 0, false);
      put(fig, new THREE.Mesh(new THREE.CylinderGeometry(0.092, 0.1, 0.1, 24), toon(L.top2)), 0, 0.3, 0, false);
      put(fig, new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.1, 0.01), toon(L.accent)), 0, 0.3, 0.098, false);
      for (const side of [-1, 1]) {
        const wing = put(fig, new THREE.Mesh(new THREE.ConeGeometry(0.028, 0.06, 12), toon('#16151a')), side * 0.032, 0.385, 0.075, false);
        wing.rotation.z = (side * Math.PI) / 2;
      }
    } else {
      // A hoodie: hem, pocket, drawstrings and the hood behind the neck.
      put(fig, new THREE.Mesh(new THREE.CylinderGeometry(0.112, 0.112, 0.04, 24), toon(L.top)), 0, 0.2);
      put(fig, new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.05, 0.02), toon(L.accent)), 0, 0.25, 0.1, false);
      for (const side of [-1, 1]) {
        put(fig, new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.07, 6), toon(L.top2)), side * 0.025, 0.345, 0.093, false);
      }
      const hood = put(fig, new THREE.Mesh(new THREE.TorusGeometry(0.07, 0.03, 10, 24), toon(L.top)), 0, 0.39, -0.03);
      hood.rotation.x = Math.PI / 2 - 0.4;
      put(fig, new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.115, 0.05, 24), toon(L.bottom)), 0, 0.175);
    }

    // Arms, pivoting at the shoulder.
    for (const [arm, x] of [[this.armL, -0.11], [this.armR, 0.11]] as const) {
      arm.position.set(x, 0.37, 0);
      put(arm, new THREE.Mesh(new THREE.CapsuleGeometry(0.032, 0.09, 6, 12), toon(L.top)), 0, -0.06);
      if (her) put(arm, new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.06, 0.06, 16, 1, true), toon(L.top)), 0, -0.12, 0, false);
      put(arm, new THREE.Mesh(new THREE.SphereGeometry(0.036, 12, 10), skin), 0, -0.155);
      fig.add(arm);
    }

    // Head: face, eyes, cheeks, mouth, hair.
    const head = new THREE.Group();
    head.position.y = 0.6;
    const face = put(head, new THREE.Mesh(new THREE.SphereGeometry(0.2, 32, 24), skin));
    face.scale.set(1, 0.94, 0.95);
    const eye = new THREE.MeshBasicMaterial({ map: eyeTexture(L.eyes), transparent: true });
    for (const x of [-0.072, 0.072]) {
      const e = new THREE.Mesh(new THREE.PlaneGeometry(0.075, 0.1), eye);
      e.position.set(x, -0.03, 0.188);
      e.rotation.y = x * 2.6;
      head.add(e);
    }
    const blush = new THREE.MeshBasicMaterial({ color: '#f4a2a6', transparent: true, opacity: 0.5 });
    for (const x of [-0.11, 0.11]) {
      const cheek = new THREE.Mesh(new THREE.CircleGeometry(0.022, 16), blush);
      cheek.scale.x = 1.5;
      cheek.position.set(x, -0.085, 0.16);
      cheek.rotation.y = x * 4.5;
      head.add(cheek);
    }
    const mouth = new THREE.Mesh(new THREE.TorusGeometry(0.014, 0.004, 6, 12, Math.PI), new THREE.MeshBasicMaterial({ color: '#6b3238' }));
    mouth.rotation.z = Math.PI;
    mouth.position.set(0, -0.105, 0.185);
    head.add(mouth);
    const hair = toon(L.hair);
    const cap = put(head, new THREE.Mesh(new THREE.SphereGeometry(0.215, 32, 24, 0, Math.PI * 2, 0, Math.PI * 0.56), hair), 0, 0.012, -0.012);
    cap.rotation.x = -0.5;
    if (her) this.herHair(head, put, L, hair);
    else {
      // Short messy hair: spiky bangs swept to one side, tufts on the crown.
      for (const [x, len, tilt] of [[-0.14, 0.09, 0.7], [-0.085, 0.1, 0.45], [-0.025, 0.105, 0.3], [0.035, 0.1, 0.15], [0.095, 0.09, -0.05], [0.145, 0.08, -0.3]] as const) {
        const lock = put(head, new THREE.Mesh(new THREE.ConeGeometry(1, 1, 10), hair), x, 0.1 - len * 0.2, 0.15 - Math.abs(x) * 0.28, false);
        lock.scale.set(0.045, len * 1.4, 0.03);
        lock.rotation.set(Math.PI - 0.45, 0, tilt + Math.PI);
      }
      for (const [x, z, rz, rx] of [[0, 0.04, 0.2, -0.5], [-0.08, -0.06, 0.6, -0.2], [0.08, -0.07, -0.6, -0.2], [0.02, -0.14, 0.1, 0.5]] as const) {
        const tuft = put(head, new THREE.Mesh(new THREE.ConeGeometry(0.05, 0.1, 10), hair), x, 0.2, z, false);
        tuft.rotation.set(rx, 0, rz);
      }
      for (const side of [-1, 1]) {
        const temple = put(head, new THREE.Mesh(new THREE.SphereGeometry(0.07, 12, 10), hair), side * 0.175, -0.01, -0.04, false);
        temple.scale.set(0.45, 1, 1.1);
      }
      cap.rotation.x = -0.3;
      cap.scale.set(1.02, 1.04, 1.05);
    }
    fig.add(head);
  }

  /** Her bangs, side locks, braids fading to lavender, and cat ears. */
  private herHair(
    head: THREE.Group,
    put: (parent: THREE.Object3D, mesh: THREE.Mesh, x?: number, y?: number, z?: number, lined?: boolean) => THREE.Mesh,
    L: Look,
    hair: THREE.Material
  ): void {
    for (const [x, len, tilt] of [[-0.13, 0.1, 0.5], [-0.065, 0.085, 0.22], [0.065, 0.085, -0.22], [0.13, 0.1, -0.5]] as const) {
      const lock = put(head, new THREE.Mesh(new THREE.SphereGeometry(1, 14, 10), hair), x, 0.085 - len * 0.35, 0.155 - Math.abs(x) * 0.3, false);
      lock.scale.set(0.042, len, 0.026);
      lock.rotation.set(-0.4, 0, tilt);
    }
    for (const side of [-1, 1]) {
      const lock = put(head, new THREE.Mesh(new THREE.CapsuleGeometry(0.03, 0.24, 6, 12), toon(L.hairEnd)), side * 0.185, -0.15, 0.04);
      lock.rotation.z = side * 0.12;
      for (let i = 0; i < 5; i++) {
        const color = new THREE.Color(L.hair).lerp(new THREE.Color(L.hairEnd), 0.3 + i * 0.17);
        put(head, new THREE.Mesh(new THREE.SphereGeometry(0.05 - i * 0.004, 12, 10), toon(`#${color.getHexString()}`)), side * (0.13 - i * 0.008), -0.22 - i * 0.07, -0.13);
      }
      const ear = new THREE.Group();
      ear.position.set(side * 0.13, 0.15, -0.02);
      ear.rotation.set(-0.15, 0, -side * 0.42);
      const outer = put(ear, new THREE.Mesh(new THREE.ConeGeometry(0.085, 0.14, 4), hair), 0, 0.06);
      outer.scale.z = 0.55;
      outer.rotation.y = Math.PI / 4;
      const inner = put(ear, new THREE.Mesh(new THREE.ConeGeometry(0.05, 0.09, 4), toon('#cbb8f0')), 0, 0.045, 0.022, false);
      inner.scale.z = 0.35;
      inner.rotation.y = Math.PI / 4;
      head.add(ear);
    }
    const back = put(head, new THREE.Mesh(new THREE.CapsuleGeometry(0.18, 0.12, 8, 20), hair), 0, -0.08, -0.07);
    back.scale.z = 0.75;
  }
}

/** What a board page reads from `window.aiko` to make its players. */
export interface BoardCharacter {
  /** The active character: no body means an orb (Jarvis). */
  character?: { body: boolean; orb: string };
  /** The character's own VRM, from an app new enough to hand it over (D147). */
  avatar?: () => Promise<ArrayBuffer | null>;
}

/** How big the players stand on a board. */
export const PLAYER_SCALE = 1.9;

/**
 * Her and the person, for a board: her built figure at once, then her own
 * VRM once the app has handed it over; an orb for a character with no body.
 */
export function boardPlayers(aiko: BoardCharacter): { her: Player; you: Player } {
  const character = aiko.character ?? { body: true, orb: '' };
  const her = character.body ? new Player(AIKO) : new Player({ orb: character.orb || '#4aa3ff' });
  const you = new Player(PERSON);
  her.root.scale.setScalar(PLAYER_SCALE);
  you.root.scale.setScalar(PLAYER_SCALE);
  if (character.body && typeof aiko.avatar === 'function') {
    aiko
      .avatar()
      .then((model) => (model ? her.wear(model) : undefined))
      .catch((error: unknown) => console.warn('Her VRM did not load; the built figure plays', error));
  }
  return { her, you };
}
