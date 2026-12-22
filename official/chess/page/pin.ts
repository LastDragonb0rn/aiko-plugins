/**
 * The 3D board stays put (owner, 2026-12-22): a tap on a square used to turn
 * the table a little, because every press was also a drag of the camera. Now
 * the view is pinned from the start. «Turn the board» unpins it: a drag turns
 * it and a pinch zooms; «Pin this view» keeps what is on screen, for this
 * device, through new games, a resize and the next visit. Checkers uses it too.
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

export const viewKey = (game: string) => `aiko.${game}.camera`;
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

export function keepView(game: string, view: View): void {
  keep(viewKey(game), JSON.stringify(view));
}

/** The view pinned on this device, or null for the board's own. */
export function pinnedView(game: string): View | null {
  try {
    const view = JSON.parse(recall(viewKey(game)) ?? 'null') as View | null;
    return view && [view.turn, view.tilt, view.zoom].every(Number.isFinite) && view.zoom > 0 ? view : null;
  } catch {
    return null;
  }
}

/** Whether a press that ended here was a turn of the board, not a tap. */
export function turned(from: { x: number; y: number } | null, to: { x: number; y: number }): boolean {
  return !!from && Math.hypot(to.x - from.x, to.y - from.y) > TURN_PX;
}

/** What of three.js's OrbitControls the pin needs. */
interface Controls {
  enabled: boolean;
  enableDamping: boolean;
  target: THREE.Vector3;
  update(): unknown;
}

/**
 * The pin on one board: `button` lets it turn and pins it again. Call
 * `fitted(side)` whenever the camera has just been fitted to the board, and
 * drop a press for which `wasTurn` is true.
 */
export function pinBoard(board: {
  game: string;
  camera: THREE.Camera;
  controls: Controls;
  canvas: HTMLElement;
  button: HTMLElement;
  text: (key: string) => string;
}): { fitted(side: number): void; wasTurn(event: PointerEvent): boolean } {
  const { game, camera, controls, canvas, button, text } = board;
  let pinned = true;
  let side = 1;
  let distance = 1;
  let pressedAt: { x: number; y: number } | null = null;
  const show = () => {
    controls.enabled = !pinned;
    button.textContent = text(pinned ? 'Turn the board' : 'Pin this view');
    button.setAttribute('aria-pressed', String(pinned));
  };
  canvas.addEventListener('pointerdown', (event) => {
    // A second finger is a pinch, never a tap.
    pressedAt = event.isPrimary ? { x: event.clientX, y: event.clientY } : { x: -1e6, y: -1e6 };
  });
  button.addEventListener('click', () => {
    if (!pinned) {
      const view = viewOf(camera, controls.target, side, distance);
      keepView(game, view);
      // A turn still gliding to a stop would carry the board past the pinned view.
      controls.enableDamping = false;
      controls.update();
      controls.enableDamping = true;
      applyView(camera, controls.target, side, distance, view);
    }
    pinned = !pinned;
    show();
  });
  show();
  return {
    fitted(now) {
      side = now;
      distance = camera.position.distanceTo(controls.target);
      const view = pinnedView(game);
      if (view) applyView(camera, controls.target, side, distance, view);
    },
    wasTurn: (event) => !pinned && turned(pressedAt, { x: event.clientX, y: event.clientY }),
  };
}
