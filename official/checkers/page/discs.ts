/**
 * Draughts pieces: round, heavy discs of polished stone with two grooves
 * round the rim and a sunk ring on top. A king is two discs stacked, with a
 * small gold crown on top.
 */

import * as THREE from 'three';

export const RADIUS = 0.46;
export const HEIGHT = 0.17;

const gold = new THREE.MeshStandardMaterial({ color: '#d6a843', roughness: 0.3, metalness: 0.65 });

/** One disc, its foot at y = 0. */
export function disc(body: THREE.Material, cut: THREE.Material): THREE.Group {
  const group = new THREE.Group();
  // A rounded edge: the profile turned round the axis.
  const r = RADIUS;
  const h = HEIGHT;
  const profile = [
    [0, 0], [r - 0.04, 0], [r - 0.01, 0.012], [r, 0.04], [r, h - 0.04], [r - 0.01, h - 0.012], [r - 0.04, h], [0, h],
  ].map(([x, y]) => new THREE.Vector2(x, y));
  const shell = new THREE.Mesh(new THREE.LatheGeometry(profile, 56), body);
  shell.castShadow = true;
  shell.receiveShadow = true;
  group.add(shell);
  for (const y of [h * 0.36, h * 0.64]) {
    const groove = new THREE.Mesh(new THREE.TorusGeometry(r + 0.002, 0.009, 6, 56), cut);
    groove.rotation.x = Math.PI / 2;
    groove.position.y = y;
    group.add(groove);
  }
  for (const ring of [0.3, 0.17]) {
    const inset = new THREE.Mesh(new THREE.TorusGeometry(r * ring * 1.4, 0.012, 6, 48), cut);
    inset.rotation.x = Math.PI / 2;
    inset.position.y = h + 0.001;
    inset.scale.z = 0.4;
    group.add(inset);
  }
  return group;
}

/** A small gold crown: a band with five points. */
export function crown(): THREE.Group {
  const group = new THREE.Group();
  const band = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.06, 32, 1, true), gold);
  band.position.y = 0.03;
  band.castShadow = true;
  group.add(band);
  for (let i = 0; i < 5; i += 1) {
    const a = (i / 5) * Math.PI * 2;
    const point = new THREE.Mesh(new THREE.ConeGeometry(0.035, 0.09, 10), gold);
    point.position.set(Math.cos(a) * 0.16, 0.1, Math.sin(a) * 0.16);
    point.castShadow = true;
    group.add(point);
    const pearl = new THREE.Mesh(new THREE.SphereGeometry(0.017, 10, 8), gold);
    pearl.position.set(Math.cos(a) * 0.16, 0.15, Math.sin(a) * 0.16);
    group.add(pearl);
  }
  return group;
}

/**
 * A piece: one disc, or two with a crown for a king. The top disc and the
 * crown are named `top` and `crown`, so a man crowned on the board can get
 * them dropped on from above.
 */
export function makeDisc(king: boolean, body: THREE.Material, cut: THREE.Material): THREE.Group {
  const piece = new THREE.Group();
  piece.add(disc(body, cut));
  if (king) crownPiece(piece, body, cut);
  return piece;
}

/** Put the second disc and the crown on a piece; returns them, for animating the drop. */
export function crownPiece(piece: THREE.Group, body: THREE.Material, cut: THREE.Material): THREE.Group {
  const top = new THREE.Group();
  top.name = 'top';
  const second = disc(body, cut);
  top.add(second);
  const c = crown();
  c.position.y = HEIGHT;
  top.add(c);
  top.position.y = HEIGHT;
  piece.add(top);
  piece.userData.king = true;
  return top;
}
