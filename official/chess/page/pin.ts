/**
 * The 3D board stays put (owner, 2026-12-22): a tap on a square used to turn
 * the table a little, because every press was also a drag of the camera. Now
 * the view is pinned from the start. «Turn the board» unpins it: a drag turns
 * it and a pinch zooms; «Pin this view» keeps what is on screen, for this
 * device, through new games, a resize and the next visit.
 */
import * as THREE from 'three';
import { keep, recall } from '../../_table/store.ts';

/** A view from the person's own side, so it holds for white and for black alike. */
export interface View {
  /** Turn around the board from straight behind the person's side, radians. */
  turn: number;
  /** Angle from straight above, radians. */
  tilt: number;
  /** Distance as a share of the one that fits the whole board on this screen. */
  zoom: number;
}

export const VIEW_KEY = 'aiko.chess.camera';
/** A finger that moves farther than this (CSS px) turned the board and tapped nothing. */
export const TURN_PX = 10;

/** The camera's view now; `side` is 1 for the person at +z, -1 at -z. */
export function viewOf(camera: THREE.Camera, target: THREE.Vector3, side: number, fitted: number): View {
  const offset = camera.position.clone().sub(target);
  const s = new THREE.Spherical().setFromVector3(new THREE.Vector3(offset.x * side, offset.y, offset.z * side));
  return { turn: s.theta, tilt: s.phi, zoom: s.radius / fitted };
}

/** Puts the camera where `view` says, looking at `target`. */
export function applyView(camera: THREE.Camera, target: THREE.Vector3, side: number, fitted: number, view: View): void {
  const offset = new THREE.Vector3().setFromSphericalCoords(view.zoom * fitted, view.tilt, view.turn);
  camera.position.set(target.x + offset.x * side, target.y + offset.y, target.z + offset.z * side);
  camera.lookAt(target);
}

export function keepView(view: View): void {
  keep(VIEW_KEY, JSON.stringify(view));
}

/** The view pinned on this device, or null for the board's own. */
export function pinnedView(): View | null {
  try {
    const view = JSON.parse(recall(VIEW_KEY) ?? 'null') as View | null;
    return view && [view.turn, view.tilt, view.zoom].every(Number.isFinite) && view.zoom > 0 ? view : null;
  } catch {
    return null;
  }
}

/** Whether a press that ended here was a turn of the board, not a tap. */
export function turned(from: { x: number; y: number } | null, to: { x: number; y: number }): boolean {
  return !!from && Math.hypot(to.x - from.x, to.y - from.y) > TURN_PX;
}
