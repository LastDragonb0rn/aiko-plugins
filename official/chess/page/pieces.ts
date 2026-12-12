/** Chess pieces as turned (lathe) shapes, a carved knight, and a crown or cross on top. */

import * as THREE from 'three';

export type Kind = 'P' | 'N' | 'B' | 'R' | 'Q' | 'K';

const lathe = (points: [number, number][], segments = 40) =>
  new THREE.LatheGeometry(points.map(([r, y]) => new THREE.Vector2(r, y)), segments);

// A shared foot for every piece: a wide rounded base.
const BASE: [number, number][] = [
  [0, 0], [0.36, 0], [0.38, 0.04], [0.36, 0.08], [0.3, 0.1], [0.3, 0.14], [0.25, 0.17],
];

const PROFILES: Record<Exclude<Kind, 'N'>, [number, number][]> = {
  P: [...BASE, [0.17, 0.3], [0.13, 0.48], [0.18, 0.52], [0.18, 0.55], [0.1, 0.58], [0.15, 0.64], [0.16, 0.72], [0.12, 0.8], [0.05, 0.84], [0, 0.85]],
  R: [...BASE, [0.22, 0.32], [0.2, 0.62], [0.27, 0.66], [0.27, 0.86], [0.2, 0.86], [0.2, 0.8], [0, 0.8]],
  B: [...BASE, [0.17, 0.35], [0.12, 0.66], [0.2, 0.7], [0.2, 0.73], [0.11, 0.76], [0.16, 0.86], [0.16, 0.98], [0.1, 1.08], [0.04, 1.12], [0.06, 1.15], [0, 1.18]],
  Q: [...BASE, [0.2, 0.36], [0.13, 0.82], [0.23, 0.86], [0.23, 0.9], [0.13, 0.93], [0.2, 1.12], [0.22, 1.16], [0.12, 1.18], [0.06, 1.22], [0, 1.23]],
  K: [...BASE, [0.2, 0.38], [0.14, 0.9], [0.24, 0.94], [0.24, 0.98], [0.14, 1.01], [0.21, 1.2], [0.21, 1.24], [0, 1.25]],
};

function knight(material: THREE.Material): THREE.Group {
  const group = new THREE.Group();
  group.add(new THREE.Mesh(lathe([...BASE, [0.22, 0.24], [0.24, 0.3], [0, 0.3]]), material));
  // The horse's head in profile, carved to a thickness.
  const shape = new THREE.Shape();
  const outline: [number, number][] = [
    [-0.2, 0], [0.2, 0], [0.2, 0.22], [0.12, 0.42], [0.16, 0.56], [0.1, 0.68], [0.02, 0.74],
    [-0.08, 0.72], [-0.26, 0.56], [-0.3, 0.46], [-0.22, 0.42], [-0.1, 0.48], [-0.04, 0.4],
    [-0.16, 0.26], [-0.2, 0.12],
  ];
  shape.moveTo(...outline[0]);
  outline.slice(1).forEach(([x, y]) => shape.lineTo(x, y));
  const head = new THREE.ExtrudeGeometry(shape, { depth: 0.18, bevelEnabled: true, bevelThickness: 0.04, bevelSize: 0.03, bevelSegments: 3 });
  head.translate(0, 0, -0.09);
  const mesh = new THREE.Mesh(head, material);
  mesh.position.y = 0.28;
  group.add(mesh);
  return group;
}

export function makePiece(kind: Kind, white: boolean, material: THREE.Material): THREE.Group {
  if (kind === 'N') {
    const horse = knight(material);
    // Each side's knights look at the other side.
    horse.rotation.y = white ? Math.PI / 2 : -Math.PI / 2;
    return finish(horse, kind);
  }
  const group = new THREE.Group();
  group.add(new THREE.Mesh(lathe(PROFILES[kind]), material));
  if (kind === 'R') {
    for (let i = 0; i < 6; i++) {
      const tooth = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.08, 0.1), material);
      const a = (i / 6) * Math.PI * 2;
      tooth.position.set(Math.cos(a) * 0.23, 0.9, Math.sin(a) * 0.23);
      tooth.rotation.y = -a;
      group.add(tooth);
    }
  }
  if (kind === 'Q') {
    for (let i = 0; i < 8; i++) {
      const ball = new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 8), material);
      const a = (i / 8) * Math.PI * 2;
      ball.position.set(Math.cos(a) * 0.2, 1.17, Math.sin(a) * 0.2);
      group.add(ball);
    }
  }
  if (kind === 'K') {
    const upright = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.22, 0.06), material);
    upright.position.y = 1.36;
    const arm = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.06, 0.06), material);
    arm.position.y = 1.39;
    group.add(upright, arm);
  }
  return finish(group, kind);
}

function finish(group: THREE.Group, kind: Kind): THREE.Group {
  group.traverse((o) => {
    if ((o as THREE.Mesh).isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
    }
  });
  group.userData.kind = kind;
  // Pieces are big next to the little players.
  group.scale.setScalar(1.15);
  return group;
}
