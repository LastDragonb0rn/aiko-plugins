/**
 * Carved chess pieces in a classic tournament style, heavy and polished like
 * stone: smooth turned bodies with collars and beads, battlements on the
 * rook, a cut mitre on the bishop, a coronet on the queen, a crown and cross
 * on the king and a sculpted horse with a mane for the knight.
 */

import * as THREE from 'three';

export type Kind = 'P' | 'N' | 'B' | 'R' | 'Q' | 'K';

/** A turned body from profile points, smoothed through a spline. */
function turned(points: [number, number][], material: THREE.Material, segments = 48): THREE.Mesh {
  const curve = new THREE.SplineCurve(points.map(([r, y]) => new THREE.Vector2(r, y)));
  const smooth = curve.getPoints(points.length * 6).map((p) => new THREE.Vector2(Math.max(0, p.x), p.y));
  smooth[0].x = 0;
  smooth[smooth.length - 1].x = 0;
  return new THREE.Mesh(new THREE.LatheGeometry(smooth, segments), material);
}

// Every piece stands on the same stepped foot.
const FOOT: [number, number][] = [
  [0, 0], [0.33, 0], [0.37, 0.02], [0.38, 0.05], [0.35, 0.08], [0.31, 0.1], [0.31, 0.13], [0.27, 0.16], [0.22, 0.19],
];

const PROFILES: Record<'P' | 'R' | 'B' | 'Q' | 'K', [number, number][]> = {
  P: [...FOOT, [0.17, 0.27], [0.13, 0.38], [0.12, 0.44], [0.2, 0.47], [0.2, 0.5], [0.12, 0.53], [0.13, 0.57], [0.17, 0.62], [0.18, 0.69], [0.15, 0.76], [0.09, 0.8], [0, 0.82]],
  R: [...FOOT, [0.23, 0.26], [0.2, 0.36], [0.19, 0.56], [0.22, 0.62], [0.27, 0.65], [0.27, 0.8], [0.22, 0.8], [0.21, 0.76], [0, 0.76]],
  B: [...FOOT, [0.18, 0.28], [0.13, 0.45], [0.11, 0.62], [0.22, 0.66], [0.22, 0.7], [0.11, 0.73], [0.13, 0.78], [0.18, 0.86], [0.19, 0.95], [0.15, 1.05], [0.07, 1.12], [0.05, 1.14], [0.07, 1.17], [0.06, 1.21], [0, 1.22]],
  Q: [...FOOT, [0.21, 0.28], [0.16, 0.45], [0.12, 0.74], [0.24, 0.78], [0.24, 0.82], [0.13, 0.85], [0.15, 0.92], [0.22, 1.04], [0.25, 1.1], [0.2, 1.12], [0.1, 1.14], [0, 1.15]],
  K: [...FOOT, [0.21, 0.28], [0.16, 0.45], [0.13, 0.8], [0.25, 0.84], [0.25, 0.88], [0.14, 0.91], [0.16, 0.98], [0.23, 1.12], [0.24, 1.18], [0.19, 1.2], [0, 1.2]],
};

const bead = (material: THREE.Material, r: number, y: number) => {
  const ring = new THREE.Mesh(new THREE.TorusGeometry(r, 0.018, 10, 40), material);
  ring.rotation.x = Math.PI / 2;
  ring.position.y = y;
  return ring;
};

function rook(material: THREE.Material): THREE.Group {
  const group = new THREE.Group();
  group.add(turned(PROFILES.R, material));
  // Battlements: five merlons around the top.
  for (let i = 0; i < 5; i++) {
    const a = (i / 5) * Math.PI * 2;
    const merlon = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.1, 0.08), material);
    merlon.position.set(Math.cos(a) * 0.235, 0.84, Math.sin(a) * 0.235);
    merlon.rotation.y = -a + Math.PI / 2;
    group.add(merlon);
  }
  // Courses of stone on the tower.
  for (const y of [0.4, 0.48]) group.add(bead(material, 0.195, y));
  return group;
}

function bishop(material: THREE.Material, slit: THREE.Material): THREE.Group {
  const group = new THREE.Group();
  group.add(turned(PROFILES.B, material));
  // The mitre's cut, slanting across the head.
  const cut = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.035, 0.02), slit);
  cut.position.set(0, 0.97, 0.13);
  cut.rotation.set(-0.35, 0, 0.6);
  group.add(cut, bead(material, 0.12, 0.6));
  return group;
}

function queen(material: THREE.Material): THREE.Group {
  const group = new THREE.Group();
  group.add(turned(PROFILES.Q, material));
  // A coronet of points, each tipped with a pearl, and an orb on top.
  for (let i = 0; i < 9; i++) {
    const a = (i / 9) * Math.PI * 2;
    const point = new THREE.Mesh(new THREE.ConeGeometry(0.035, 0.09, 8), material);
    point.position.set(Math.cos(a) * 0.215, 1.15, Math.sin(a) * 0.215);
    point.rotation.set(Math.sin(a) * 0.35, 0, -Math.cos(a) * 0.35);
    const pearl = new THREE.Mesh(new THREE.SphereGeometry(0.025, 10, 8), material);
    pearl.position.set(Math.cos(a) * 0.235, 1.2, Math.sin(a) * 0.235);
    group.add(point, pearl);
  }
  const orb = new THREE.Mesh(new THREE.SphereGeometry(0.075, 20, 14), material);
  orb.position.y = 1.2;
  group.add(orb, bead(material, 0.14, 0.62));
  return group;
}

function king(material: THREE.Material): THREE.Group {
  const group = new THREE.Group();
  group.add(turned(PROFILES.K, material));
  // A closed crown with a cross.
  const crown = turned([[0, 1.18], [0.17, 1.19], [0.19, 1.24], [0.14, 1.32], [0.07, 1.36], [0, 1.37]], material, 32);
  const upright = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.24, 0.06), material);
  upright.position.y = 1.48;
  const arm = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.06, 0.06), material);
  arm.position.y = 1.51;
  group.add(crown, upright, arm, bead(material, 0.15, 0.66));
  return group;
}

function knight(material: THREE.Material, dark: THREE.Material): THREE.Group {
  const group = new THREE.Group();
  group.add(turned([...FOOT, [0.24, 0.24], [0.25, 0.3], [0, 0.3]], material));
  // The horse in profile: arched neck, brow, muzzle and jaw, carved thick.
  const shape = new THREE.Shape();
  shape.moveTo(-0.2, 0);
  shape.lineTo(0.2, 0);
  shape.quadraticCurveTo(0.24, 0.2, 0.14, 0.36);
  shape.quadraticCurveTo(0.1, 0.44, 0.15, 0.56);
  shape.quadraticCurveTo(0.17, 0.66, 0.08, 0.74);
  shape.lineTo(0.06, 0.84); // ear
  shape.lineTo(0.0, 0.75);
  shape.quadraticCurveTo(-0.12, 0.74, -0.22, 0.62);
  shape.quadraticCurveTo(-0.33, 0.5, -0.3, 0.44); // muzzle
  shape.quadraticCurveTo(-0.27, 0.39, -0.19, 0.42);
  shape.quadraticCurveTo(-0.1, 0.44, -0.06, 0.38); // jaw
  shape.quadraticCurveTo(-0.17, 0.24, -0.2, 0);
  const head = new THREE.ExtrudeGeometry(shape, {
    depth: 0.16,
    bevelEnabled: true,
    bevelThickness: 0.05,
    bevelSize: 0.04,
    bevelSegments: 5,
    curveSegments: 16,
  });
  head.translate(0, 0, -0.08);
  const horse = new THREE.Mesh(head, material);
  horse.position.y = 0.28;
  group.add(horse);
  // The mane: a ridge of locks down the back of the neck.
  for (let i = 0; i < 6; i++) {
    const t = i / 5;
    const lock = new THREE.Mesh(new THREE.SphereGeometry(0.05, 10, 8), material);
    lock.scale.set(0.7, 1, 1.5);
    lock.position.set(0.16 - t * 0.02 + Math.sin(t * 3) * 0.02, 0.38 + 0.6 * (1 - t) * 0.6 + t * 0.06, 0);
    lock.position.y = 0.42 + (1 - t) * 0.0 + t * 0.0 + 0.06 * i;
    lock.position.x = 0.17 - 0.012 * i;
    group.add(lock);
  }
  // Eyes and a nostril.
  for (const z of [-0.13, 0.13]) {
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.022, 10, 8), dark);
    eye.position.set(-0.05, 0.92, z);
    group.add(eye);
  }
  return group;
}

export function makePiece(kind: Kind, white: boolean, material: THREE.Material, accent: THREE.Material): THREE.Group {
  let piece: THREE.Group;
  if (kind === 'N') {
    piece = knight(material, accent);
    // Each side's knights look across the board, a little toward the centre.
    piece.rotation.y = white ? Math.PI / 2 : -Math.PI / 2;
  } else if (kind === 'R') piece = rook(material);
  else if (kind === 'B') piece = bishop(material, accent);
  else if (kind === 'Q') piece = queen(material);
  else if (kind === 'K') piece = king(material);
  else {
    piece = new THREE.Group();
    piece.add(turned(PROFILES.P, material), bead(material, 0.135, 0.45));
  }
  piece.traverse((o) => {
    if ((o as THREE.Mesh).isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
    }
  });
  piece.userData.kind = kind;
  piece.scale.setScalar(1.05);
  return piece;
}
