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
  /** Distance as a share of the one that fits the whole board on this screen at this turn. */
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

/** The board on this screen: what must stay in the picture whatever way it is turned. */
export interface Frame {
  /** Half the width that must show, in world units; the board is centred on 0, 0. */
  half: number;
  /** How much of the picture's half-width it may take. */
  wide: number;
  /** Where the middle of the board stands between the bottom (-1) and the top (1). */
  mid: number;
  /** The lowest the board may go, in the picture's own -1 (bottom) to 1 (top). */
  low: number;
}

/** The farthest a straight board stands on a tablet: the haze looks right up to there. */
const HAZE = 30;

/** How far the page's own view is turned away from before the whole board must show. */
const TURNED = Math.PI / 6;

/** How much of the picture the board may take, as in `fit.ts`. */
const MARGIN = 0.94;

/** The same for a turned board: its frame and the players beside it need room too. */
const TURNED_MARGIN = 0.88;

/** How much wider the board's wooden frame is than the part that must show. */
const EDGE = 1.04;

/** The board's corners as they fall in the picture: its left, right, bottom and top edge. */
export function edges(camera: THREE.Camera, half: number): { left: number; right: number; low: number; high: number } {
  camera.updateMatrixWorld();
  const all = { left: Infinity, right: -Infinity, low: Infinity, high: -Infinity };
  const point = new THREE.Vector3();
  for (const x of [-half, half]) {
    for (const z of [-half, half]) {
      point.set(x, 0, z).project(camera);
      // Behind the camera: nowhere near on screen.
      if (point.z > 1) return { left: -Infinity, right: Infinity, low: -Infinity, high: Infinity };
      all.left = Math.min(all.left, point.x);
      all.right = Math.max(all.right, point.x);
      all.low = Math.min(all.low, point.y);
      all.high = Math.max(all.high, point.y);
    }
  }
  return all;
}

/**
 * Puts the camera where `view` says, with the whole board in the picture and
 * in its middle. A turned board is wider than a straight one, and the camera
 * aimed at the person's side of it, so turned at the same distance it ran off
 * the edge of the screen (CH13). Returns the distance that fits at this turn,
 * which `view.zoom` is a share of.
 */
export function applyView(camera: THREE.Camera, target: THREE.Vector3, side: number, view: View, frame: Frame): number {
  const { half, wide, mid, low } = frame;
  const toward = new THREE.Vector3(Math.sin(view.turn) * side, 0, Math.cos(view.turn) * side);
  const right = new THREE.Vector3(toward.z, 0, -toward.x);
  /** How deep and wide the board is, seen from this turn. */
  const span = 2 * half * (Math.abs(Math.cos(view.turn)) + Math.abs(Math.sin(view.turn)));
  let shift = 0;
  let reach = 0;
  const place = (distance: number) => {
    target.copy(toward).multiplyScalar(reach).addScaledVector(right, shift);
    camera.position.setFromSphericalCoords(distance, view.tilt, view.turn);
    camera.position.x *= side;
    camera.position.z *= side;
    camera.position.add(target);
    camera.lookAt(target);
  };
  let fit = 0;
  // In perspective the nearer corner lies farther from the middle, so the aim
  // moves until the board stands where it should; each step refines the last.
  for (let step = 0; step < 8; step++) {
    let near = 1;
    let far = 80;
    for (let i = 0; i < 18; i++) {
      fit = (near + far) / 2;
      place(fit);
      const now = edges(camera, half);
      if (now.right - now.left <= 2 * wide && now.low >= low && now.high <= MARGIN) far = fit;
      else near = fit;
    }
    fit = far;
    place(fit);
    const now = edges(camera, half);
    shift += ((now.left + now.right) / (now.right - now.left) / 2) * span;
    reach += ((mid - (now.low + now.high) / 2) / (now.high - now.low)) * span;
  }
  place(fit * view.zoom);
  return fit;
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
  maxDistance: number;
  target: THREE.Vector3;
  update(): unknown;
}

/**
 * The pin on one board: `button` lets it turn and pins it again. Call
 * `fitted(side)` whenever the camera has just been fitted to the board and
 * `frame()` before each picture, and drop a press for which `wasTurn` is true.
 */
export function pinBoard(board: {
  game: string;
  camera: THREE.Camera;
  controls: Controls;
  canvas: HTMLElement;
  button: HTMLElement;
  /** The page's buttons under the board, which a turned board stays above. */
  below?: HTMLElement;
  /** What stands on the left edge of the picture: a turned board keeps clear of it. */
  beside?: HTMLElement;
  /** Half the width of the board that must stay in the picture. */
  half: number;
  /** The haze over the far side; it backs off with the camera, or it would hide the board. */
  fog: THREE.Fog;
  /** Turns the lights with the camera, by the angle from the page's own view. */
  light(angle: number): void;
  text: (key: string) => string;
}): { fitted(side: number): void; frame(): void; wasTurn(event: PointerEvent): boolean } {
  const { game, camera, controls, canvas, button, below, beside, half, fog, light, text } = board;
  const haze = { near: fog.near, far: fog.far };
  let pinned = true;
  let side = 1;
  /** The distance that fits the board at the turn shown now. */
  let distance = 1;
  let shown: View | null = null;
  /** The page's own view: how it is turned, how far it stands and where the board is in it. */
  const straight = { turn: 0, distance: 1, low: -MARGIN, mid: 0, wide: MARGIN };
  /** The lowest a turned board may go: just above the buttons. */
  let free = -MARGIN;
  let turnedWide = TURNED_MARGIN;
  const frameAt = (turn: number): Frame => {
    // On a wide screen the straight board runs a little under the picture; it
    // comes up as the board turns, so nothing jumps when a turn begins.
    const away = turn - straight.turn;
    const share = Math.min(1, Math.abs(Math.atan2(Math.sin(away), Math.cos(away))) / TURNED);
    const low = Math.min(straight.low, free);
    const mix = (own: number, turned: number) => own + (turned - own) * share;
    return { half, wide: mix(straight.wide, turnedWide), mid: mix(straight.mid, Math.max(straight.mid, 0)), low: mix(low, free) };
  };
  const clear = () => {
    const back = Math.max(0, camera.position.distanceTo(controls.target) - Math.min(straight.distance, HAZE));
    fog.near = haze.near + back;
    fog.far = haze.far + back;
    light(shown!.turn - straight.turn);
  };
  let pressedAt: { x: number; y: number } | null = null;
  const show = () => {
    controls.enabled = !pinned;
    button.textContent = text(pinned ? 'Turn the board' : 'Pin this view');
    button.setAttribute('aria-pressed', String(pinned));
  };
  const put = (view: View) => {
    distance = applyView(camera, controls.target, side, view, frameAt(view.turn));
    // A turned board stands farther away than the page's own limit allows for.
    controls.maxDistance = Math.max(controls.maxDistance, distance * 1.4);
    shown = view;
    clear();
  };
  canvas.addEventListener('pointerdown', (event) => {
    // A second finger is a pinch, never a tap.
    pressedAt = event.isPrimary ? { x: event.clientX, y: event.clientY } : { x: -1e6, y: -1e6 };
  });
  button.addEventListener('click', () => {
    if (!pinned) {
      const view = viewOf(camera, controls.target, side, distance);
      const changed = moved(view);
      // A turn still gliding to a stop would carry the board past the pinned view.
      controls.enableDamping = false;
      controls.update();
      controls.enableDamping = true;
      if (changed || pinnedView(game)) keepView(game, changed ? view : shown!);
      put(changed ? view : shown!);
    } else {
      shown = viewOf(camera, controls.target, side, distance);
    }
    pinned = !pinned;
    show();
  });
  /** Whether the person turned or zoomed the board since it was last placed. */
  const moved = (now: View) =>
    !shown || Math.abs(now.turn - shown.turn) + Math.abs(now.tilt - shown.tilt) + Math.abs(now.zoom - shown.zoom) > 1e-5;
  show();
  return {
    fitted(person) {
      side = person;
      const box = canvas.getBoundingClientRect();
      free = below && box.height ? 1 - (2 * (below.getBoundingClientRect().top - box.top)) / box.height : -MARGIN;
      // The page may show the board smaller than it could: that is its zoom.
      const now = viewOf(camera, controls.target, side, 1);
      straight.turn = now.turn;
      straight.distance = now.zoom;
      const own = edges(camera, half);
      straight.low = own.low;
      straight.mid = (own.low + own.high) / 2;
      const bar = beside?.getBoundingClientRect();
      turnedWide = bar?.width && box.width ? Math.min(TURNED_MARGIN, (1 - (2 * (bar.right - box.left)) / box.width) / EDGE) : TURNED_MARGIN;
      distance = applyView(camera.clone(), new THREE.Vector3(), side, { ...now, zoom: 1 }, frameAt(now.turn));
      const view = pinnedView(game);
      if (view) put(view);
      else {
        shown = viewOf(camera, controls.target, side, distance);
        controls.maxDistance = Math.max(controls.maxDistance, distance * 1.4);
        clear();
      }
    },
    frame() {
      if (pinned) return;
      const now = viewOf(camera, controls.target, side, distance);
      if (moved(now)) put(now);
    },
    wasTurn: (event) => !pinned && turned(pressedAt, { x: event.clientX, y: event.clientY }),
  };
}
