/**
 * The checkers app inside the Aiko app: a 3D draughts board where two little
 * players, her and the person, walk up behind a piece, lean into it and push
 * it across the board like a sledge. A piece that is taken gets knocked off
 * the board and lands among the trophies. The game itself lives in the
 * checkers plugin on Core (`official/checkers/server`); this page shows it
 * and sends the person's moves with `aiko.call`.
 *
 * The board, the players, the camera and the sounds are the chess board's
 * (`official/chess/page`), so the two games look and feel the same.
 *
 * «2D / 3D» (roadmap 6.5.7): a phone held upright starts on the flat board,
 * seen from above with squares a finger can hit (tap a piece, then a lit
 * square); a tablet and a PC start in 3D. The choice is kept per device. The
 * thin «who is winning» bar shows the pieces left on each side, the numbers
 * she is told.
 *
 * Laid out as chess 2.0 (roadmap 6.3.24): the hint and «2D / 3D» on top, her
 * row (her real name, the pieces she took, her lead) over the flat board and
 * yours under it, the numbered move list, and one row of buttons: «New
 * game» asks the side first, «Turn» for the 3D board, «⋮» holds the switches.
 * On a wide screen the rows stand in a panel beside the board.
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

import { route } from '../../chess/page/path';
import type { Obstacle } from '../../chess/page/path';
import { fitBoard } from '../../chess/page/fit';
import { pinBoard } from '../../chess/page/pin';
import { lightPlan } from '../../chess/page/lights';
import { addLights } from '../../chess/page/lamps';
import { Replay } from '../../chess/page/replay';
import { everyFrame } from '../../chess/page/loop';
import { Sounds } from '../../chess/page/sounds';
import { boardPlayers } from '../../chess/page/player';
import type { Player } from '../../chess/page/player';
import { makeDisc, crownPiece, RADIUS, HEIGHT } from './discs';
import { pathOf, legsOf, behind, hitAt, glide, lostCounts, spot as spotAt, squareOf } from './push';
import { text } from './words';
import { chosenView, drawLead, drawViewButton, switchView, type ViewMode } from '../../_table/view.ts';
import { listMoves, takenBy } from './record';
import { chooseMove, displayOrder, isDark, lastMoveSquares, movable, piecesLeft, squareSize, targets } from './flat';

declare global {
  interface Window {
    aiko: {
      call(request: Record<string, unknown>): Promise<Record<string, unknown>>;
      lang: string;
      /** The active character: no body means an orb (Jarvis). */
      character?: { body: boolean; orb: string };
      /** Her own VRM, to wear on the board (D147); missing in an older app. */
      avatar?: () => Promise<ArrayBuffer | null>;
    };
  }
}

interface Move {
  uci: string;
  san: string;
  by: 'her' | 'you';
  /** Her brain was out, so the plugin's engine made this move for her. */
  engine?: boolean;
  took?: string[];
  crowned?: boolean;
}

interface GameState {
  sound?: boolean;
  squares: string[];
  her_white: boolean;
  white_to_move: boolean;
  must_take?: boolean;
  walk?: boolean;
  moves: Move[];
  legal: string[];
  result: string;
  error?: string;
  /** Whether the «who is winning» bar is on (the plugin keeps the choice). */
  bar?: boolean;
  /** The active character's real name; '' from an older Core. */
  her_name?: string;
}

const POLL_MS = 1500;
const WALK_SPEED = 3.2;
/** How fast a player speeds up and slows down, units/s². */
const WALK_ACCEL = 9;
/** How fast a piece slides when pushed, units/s on average. */
const PUSH_SPEED = 2.1;
/** From the player's middle to the piece's middle while pushing. */
const PUSH_GAP = 0.86;
const GLIDE_MS = 520;
/** How long she thinks before her move, in ms. */
const THINK_MS = [600, 1800];
/** The longest one move may take on the board, ms; past it the move is cut short and the board set (aisuka M198). */
const MOVE_LIMIT_MS = 20000;
/** Extra time a walk or a slide gets past its own length before it ends by itself, ms. */
const SLACK_MS = 1500;

let mode: ViewMode = chosenView('checkers', window.innerWidth, window.innerHeight);
document.body.dataset.view = mode;

/** Whether the players walk and push the pieces (the plugin keeps the choice). */
let walkOn = true;
const sounds = new Sounds();
/** Distance each player has walked since their last footstep. */
const stride = new Map<unknown, number>();

const css = (name: string, fallback: string) =>
  getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;

// ---- scene ------------------------------------------------------------------------

const canvas = document.querySelector<HTMLCanvasElement>('#board')!;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
/** A tablet or phone: fewer pixels and a smaller shadow map (chess lights.ts, M168). */
const mobile = window.matchMedia?.('(pointer: coarse)').matches ?? false;
renderer.setPixelRatio(Math.min(window.devicePixelRatio, lightPlan('', 1, mobile).pixelRatio));
renderer.shadowMap.enabled = true;
// Soft edges come from the shadow's radius (three dropped PCFSoftShadowMap).
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;

const scene = new THREE.Scene();
scene.background = new THREE.Color(css('--ground', '#0e0f11'));
scene.fog = new THREE.Fog(scene.background as THREE.Color, 22, 46);

const BASE_FOV = 40;
const camera = new THREE.PerspectiveCamera(BASE_FOV, 1, 0.1, 100);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.enablePan = false;
controls.minDistance = 6;
controls.maxDistance = 24;
controls.maxPolarAngle = Math.PI * 0.44;

// Lit from over the person's shoulder, a soft fill, a rim from the far side
// to outline the players, in the theme's key (chess lights.ts, M168).
const applyLights = addLights(scene, renderer, () => css('--ground', '#0e0f11'), mobile);
applyLights(1);

const TILE = 1.35;
const HALF = TILE * 4;
/** The view stays put until the person asks to turn the board. */
const pin = pinBoard({
  game: 'checkers',
  camera,
  controls,
  canvas,
  button: document.querySelector<HTMLElement>('#pin')!,
  below: document.querySelector<HTMLElement>('#moves')!,
  half: HALF + 0.3,
  fog: scene.fog as THREE.Fog,
  light: applyLights.turn,
  // Short, to stand in one row with the other buttons on a phone.
  text: (key) => text(key === 'Turn the board' ? 'Turn' : 'Pin'),
});
const DEFAULT_DISTANCE = Math.hypot(2.2, 8.6, 11.5 - 1.4);
const FIT_MAX_DISTANCE = 40;
const spot = (square: number) => spotAt(square, TILE);

/** Wood grain drawn on a canvas: streaks of a lighter and darker tone. */
function grain(base: string, streak: string, seed: number): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d')!;
  g.fillStyle = base;
  g.fillRect(0, 0, 256, 256);
  let n = seed;
  const rnd = () => ((n = (n * 16807) % 2147483647) / 2147483647);
  g.strokeStyle = streak;
  for (let i = 0; i < 46; i++) {
    g.globalAlpha = 0.08 + rnd() * 0.18;
    g.lineWidth = 1 + rnd() * 3;
    const y = rnd() * 256;
    g.beginPath();
    g.moveTo(0, y);
    for (let x = 0; x <= 256; x += 32) g.lineTo(x, y + Math.sin(x / 40 + i) * (3 + rnd() * 5));
    g.stroke();
  }
  const texture = new THREE.CanvasTexture(c);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}
// The same brown wood as the chess board; a little smoother, so pieces glide.
const light = new THREE.MeshStandardMaterial({ map: grain('#d9b07a', '#a8763f', 7), roughness: 0.4 });
const dark = new THREE.MeshStandardMaterial({ map: grain('#6e4326', '#3f2414', 11), roughness: 0.35 });
const tiles: THREE.Mesh[] = [];
const tileGeo = new THREE.BoxGeometry(TILE, 0.12, TILE);
for (let square = 0; square < 64; square++) {
  const rank = Math.floor(square / 8);
  const file = square % 8;
  const tile = new THREE.Mesh(tileGeo, (rank + file) % 2 === 0 ? dark : light);
  const { x, z } = spot(square);
  tile.position.set(x, -0.06, z);
  tile.receiveShadow = true;
  tile.userData.square = square;
  tiles.push(tile);
  scene.add(tile);
}
const frame = new THREE.Mesh(
  new THREE.BoxGeometry(HALF * 2 + 1, 0.34, HALF * 2 + 1),
  new THREE.MeshStandardMaterial({ map: grain('#3b2316', '#1f120a', 3), roughness: 0.35 })
);
frame.position.y = -0.2;
frame.receiveShadow = true;
scene.add(frame);
const floor = new THREE.Mesh(new THREE.CircleGeometry(30, 64), new THREE.ShadowMaterial({ opacity: 0.25 }));
floor.rotation.x = -Math.PI / 2;
floor.position.y = -0.36;
floor.receiveShadow = true;
scene.add(floor);

// Polished stone pieces, and the darker stone of their grooves.
const ivory = new THREE.MeshPhysicalMaterial({ color: '#ebe3d2', roughness: 0.32, clearcoat: 0.5 });
const ebony = new THREE.MeshPhysicalMaterial({ color: '#2d2724', roughness: 0.28, clearcoat: 0.7 });
const ivoryCut = new THREE.MeshStandardMaterial({ color: '#9a8b78', roughness: 0.6 });
const ebonyCut = new THREE.MeshStandardMaterial({ color: '#0f0d0c', roughness: 0.6 });
const isWhite = (code: string) => code === 'w' || code === 'W';
const isKing = (code: string) => code === 'W' || code === 'B';
const looks = (white: boolean): [THREE.Material, THREE.Material] => (white ? [ivory, ivoryCut] : [ebony, ebonyCut]);

// ---- players ------------------------------------------------------------------

// Her mini self (her own VRM once it has come), or a floating orb for a character with no body.
const { her, you } = boardPlayers(window.aiko);
scene.add(her.root, you.root);

interface Actor {
  player: Player;
  home: THREE.Vector3;
  speed: number;
  push: number;
}
const actors: Record<'her' | 'you', Actor> = {
  her: { player: her, home: new THREE.Vector3(), speed: 0, push: 0 },
  you: { player: you, home: new THREE.Vector3(), speed: 0, push: 0 },
};

function placeHomes(herWhite: boolean): void {
  const side = (white: boolean) => (white ? HALF + 1.2 : -HALF - 1.2);
  actors.her.home.set(1.6, 0, side(herWhite));
  actors.you.home.set(-1.6, 0, side(!herWhite));
  for (const actor of Object.values(actors)) {
    actor.player.root.position.copy(actor.home);
    actor.player.root.rotation.y = actor.home.z > 0 ? Math.PI : 0;
  }
  camera.position.set(2.2, 8.6, herWhite ? -11.5 : 11.5);
  applyLights(herWhite ? -1 : 1);
  controls.target.set(0, 0, herWhite ? -1.4 : 1.4);
  personSide = herWhite ? -1 : 1;
  fitCamera();
}

/** Which side of the board the person sits on: 1 at +z, -1 at -z. */
let personSide = 1;

function fitCamera(): void {
  fitBoard(camera, controls.target, { half: HALF + 0.3, minDistance: DEFAULT_DISTANCE, maxDistance: FIT_MAX_DISTANCE, baseFov: BASE_FOV });
  controls.maxDistance = Math.max(24, camera.position.distanceTo(controls.target) + 4);
  pin.fitted(personSide);
  controls.update();
}

// ---- pieces ---------------------------------------------------------------------

const pieces = new Map<number, THREE.Group>();
/** Taken pieces, standing in rows behind the side that took them. */
const taken: THREE.Group[] = [];

function newPiece(code: string): THREE.Group {
  const white = isWhite(code);
  const piece = makeDisc(isKing(code), ...looks(white));
  piece.userData.white = white;
  piece.userData.code = code;
  return piece;
}

/** Counts the times the board was set: a move still being pushed from before stops there (M198). */
let boardEpoch = 0;

function setBoard(squares: string[]): void {
  boardEpoch += 1;
  for (const piece of pieces.values()) scene.remove(piece);
  pieces.clear();
  // A move cut short may leave a piece mid-push and taken ones in the air.
  pushing?.removeFromParent();
  pushing = null;
  for (const f of flyers.splice(0)) f.piece.removeFromParent();
  const lost = lostCounts(squares);
  for (const white of [true, false]) {
    const want = white ? lost.white : lost.black;
    const have = taken.filter((p) => !!p.userData.white === white);
    for (const piece of have.slice(want)) {
      scene.remove(piece);
      taken.splice(taken.indexOf(piece), 1);
    }
    for (let i = have.length; i < want; i += 1) toTrophies(newPiece(white ? 'w' : 'b'), false);
  }
  squares.forEach((code, square) => {
    if (!code) return;
    const piece = newPiece(code);
    const { x, z } = spot(square);
    piece.position.set(x, 0, z);
    piece.userData.square = square;
    pieces.set(square, piece);
    scene.add(piece);
  });
}

// ---- animation ------------------------------------------------------------------

const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));

interface Walk {
  path: THREE.CurvePath<THREE.Vector3>;
  length: number;
  travelled: number;
  speed: number;
  done: () => void;
}
const walking = new Map<Actor, Walk>();
const homeWalks = new Map<Actor, number>();

/** The piece being pushed now: off the `pieces` map, still on the board. */
let pushing: THREE.Group | null = null;

/** What a walker goes round: the pieces on the board and the taken ones beside it. */
function obstacles(): Obstacle[] {
  const standing: Obstacle[] = [];
  for (const piece of [...pieces.values(), ...(pushing ? [pushing] : [])]) {
    if (piece.parent === scene) standing.push({ x: piece.position.x, z: piece.position.z });
  }
  for (const piece of taken) if (piece.parent === scene) standing.push({ x: piece.position.x, z: piece.position.z, r: TILE * 0.36 });
  return standing;
}

/** Walk to a point: straight when the way is free, round the pieces in it, never through one. */
function walk(actor: Actor, x: number, z: number): Promise<void> {
  const p = actor.player.root.position;
  const corners = route({ x: p.x, z: p.z }, { x, z }, TILE, HALF, obstacles()).map((c) => new THREE.Vector3(c.x, 0, c.z));
  const path = new THREE.CurvePath<THREE.Vector3>();
  if (corners.length < 2) corners.push(new THREE.Vector3(x, 0, z));
  for (let i = 1; i < corners.length; i += 1) {
    const a = corners[i - 1];
    const b = corners[i];
    const r = Math.min(TILE * 0.3, a.distanceTo(b) / 2);
    const inA = i > 1 ? a.clone().add(b.clone().sub(a).setLength(r)) : a;
    const outB = i < corners.length - 1 ? b.clone().add(a.clone().sub(b).setLength(r)) : b;
    if (i > 1) {
      const before = corners[i - 2];
      const leave = a.clone().add(before.clone().sub(a).setLength(Math.min(r, a.distanceTo(before) / 2)));
      path.add(new THREE.QuadraticBezierCurve3(leave, a.clone(), inA));
    }
    path.add(new THREE.LineCurve3(inA, outB));
  }
  const length = Math.max(path.getLength(), 1e-6);
  return new Promise((done) => {
    walking.get(actor)?.done();
    const goal: Walk = { path, length, travelled: 0, speed: actor.speed * WALK_SPEED, done };
    walking.set(actor, goal);
    // The walk moves with the frames; when they do not come, it ends by
    // itself on the spot, so no move waits on it for good (aisuka M198).
    setTimeout(() => {
      if (walking.get(actor) !== goal) return;
      walking.delete(actor);
      actor.speed = 0;
      actor.player.root.position.set(x, 0, z);
      done();
    }, (length / WALK_SPEED) * 2000 + SLACK_MS);
  });
}

/** Stop every walk at once (a move cut short): each player stands where they are. */
function stopWalks(): void {
  for (const [actor, goal] of walking) {
    walking.delete(actor);
    actor.speed = 0;
    goal.done();
  }
}

/** Run `step(t)` for t from 0 to 1 over `ms`, once a frame. */
function tween(ms: number, step: (t: number) => void): Promise<void> {
  const began = performance.now();
  return new Promise((done) => {
    let over = false;
    const frame = () => {
      if (over) return;
      const t = Math.min(1, (performance.now() - began) / ms);
      step(t);
      if (t < 1) requestAnimationFrame(frame);
      else {
        over = true;
        done();
      }
    };
    requestAnimationFrame(frame);
    // No frames (aisuka M198): it ends anyway.
    setTimeout(() => {
      if (over) return;
      over = true;
      step(1);
      done();
    }, ms + SLACK_MS);
  });
}

/** A piece knocked off the board, flying and spinning, then among the trophies. */
interface Flyer {
  piece: THREE.Group;
  v: THREE.Vector3;
  spin: number;
  life: number;
}
const flyers: Flyer[] = [];

/** The pushed piece runs into a taken one and sends it flying off to the side. */
function knock(victim: THREE.Group, push: THREE.Vector3): void {
  sounds.play('bump');
  scene.attach(victim);
  // Off at an angle: half along the push, half sideways, away from the board's middle.
  const side = new THREE.Vector3(-push.z, 0, push.x);
  if (side.dot(victim.position) < 0) side.negate();
  const out = push.clone().multiplyScalar(0.55).add(side.multiplyScalar(0.85)).setLength(3.4);
  flyers.push({ piece: victim, v: new THREE.Vector3(out.x, 3.6, out.z), spin: 9 + Math.random() * 6, life: 0.85 });
}

function moveFlyers(dt: number): void {
  for (const f of [...flyers]) {
    f.life -= dt;
    f.v.y -= 9.8 * dt;
    f.piece.position.addScaledVector(f.v, dt);
    f.piece.rotation.x += f.spin * dt;
    f.piece.rotation.z += f.spin * 0.6 * dt;
    if (f.life <= 0) {
      flyers.splice(flyers.indexOf(f), 1);
      scene.remove(f.piece);
      f.piece.rotation.set(0, 0, 0);
      toTrophies(f.piece, true);
    }
  }
}

/** Put a taken piece among the trophies behind the side that took it. */
function toTrophies(piece: THREE.Group, pop: boolean): void {
  const white = !!piece.userData.white;
  // A taken piece goes back as a plain disc.
  piece.getObjectByName('top')?.removeFromParent();
  const side = white ? -1 : 1;
  const count = taken.filter((p) => !!p.userData.white === white).length;
  taken.push(piece);
  // Two rows of six beside where the players stand; then stacks.
  const slot = count % 12;
  const layer = Math.floor(count / 12);
  const x = (slot < 6 ? -1 : 1) * (HALF - 0.35 - (slot % 6) * 0.62);
  piece.position.set(x, layer * HEIGHT * 0.72, side * (HALF + 0.75));
  piece.rotation.set(0, 0, 0);
  if (!pop) {
    piece.scale.setScalar(0.72);
    scene.add(piece);
    return;
  }
  piece.scale.setScalar(0.001);
  scene.add(piece);
  void tween(420, (t) => {
    const k = 1 + 1.7 * Math.pow(t - 1, 3) + 0.7 * Math.pow(t - 1, 2);
    piece.scale.setScalar(Math.max(0.001, 0.72 * k));
  });
}

/** A man that reached the far row: a second disc with a crown drops onto it. */
async function crownOnBoard(piece: THREE.Group): Promise<void> {
  if (piece.userData.king) return;
  const top = crownPiece(piece, ...looks(!!piece.userData.white));
  const restY = top.position.y;
  await tween(420, (t) => {
    top.position.y = restY + (1 - t * t) * 2.2;
    top.rotation.y = (1 - t) * 3;
  });
  sounds.play('crown');
  piece.userData.code = String(piece.userData.code).toUpperCase();
}

/**
 * One push: the player leans into the piece and they slide together along
 * the diagonal, the player half a square behind. A taken piece in the way is
 * knocked off the board as the pushed one reaches it.
 */
function pushLeg(actor: Actor, piece: THREE.Group, from: number, to: number, hits: number[]): Promise<void> {
  const a = spot(from);
  const b = spot(to);
  const start = new THREE.Vector3(a.x, 0, a.z);
  const end = new THREE.Vector3(b.x, 0, b.z);
  const dir = end.clone().sub(start).normalize();
  const length = start.distanceTo(end);
  const ms = Math.max(420, (length / PUSH_SPEED) * 1000);
  const marks = hits.map((sq) => ({ at: hitAt(from, to, sq, TILE, RADIUS * 2 * 0.95), sq, done: false }));
  sounds.play('slide', 1, ms / 1000);
  let last = 0;
  return tween(ms, (t) => {
    const k = glide(t);
    piece.position.lerpVectors(start, end, k);
    // A sledge's sway: a slight tilt sideways and a lean back as it gets going.
    const sway = Math.sin(t * Math.PI) * 0.06;
    piece.rotation.set(dir.z * sway, 0, -dir.x * sway);
    const body = piece.position.clone().addScaledVector(dir, -PUSH_GAP);
    actor.player.root.position.copy(body);
    actor.player.face(piece.position.x, piece.position.z, 1);
    actor.speed = Math.min(1, ((k - last) * length) / 0.03 + 0.2);
    last = k;
    for (const m of marks) {
      if (!m.done && k >= m.at) {
        m.done = true;
        const victim = pieces.get(m.sq);
        if (victim) {
          pieces.delete(m.sq);
          knock(victim, dir);
        }
      }
    }
    if (t >= 1) piece.rotation.set(0, 0, 0);
  });
}

/**
 * Play a move. With animations on, the player walks to the corner behind the
 * piece, leans in and pushes it across, round the piece again at each turn of
 * a capture, then heads home while the game goes on. With them off, the
 * piece slides on its own.
 */
async function animateMove(actor: Actor, move: Move): Promise<void> {
  const path = pathOf(move.uci);
  const tookSquares = (move.took ?? []).map(squareOf);
  const piece = pieces.get(path[0]);
  if (!piece || path.length < 2) return;
  pieces.delete(path[0]);
  const legs = legsOf(path, tookSquares);
  // Set again meanwhile (a move cut short, a new game): this move is over.
  const epoch = boardEpoch;
  const stale = () => epoch !== boardEpoch;
  if (walkOn) {
    pushing = piece;
    for (const leg of legs) {
      actor.push = 0;
      const stand = behind(leg.from, leg.to, TILE);
      await walk(actor, stand.x, stand.z);
      if (stale()) return;
      // Square up to the piece and step in close, leaning into it.
      const s = spot(leg.from);
      const lean = new THREE.Vector3(s.x, 0, s.z).add(new THREE.Vector3(stand.x - s.x, 0, stand.z - s.z).setLength(PUSH_GAP));
      const from = actor.player.root.position.clone();
      actor.push = 1;
      await tween(160, (t) => {
        actor.player.root.position.lerpVectors(from, lean, t);
        actor.player.face(s.x, s.z, 1);
      });
      if (stale()) return;
      await pushLeg(actor, piece, leg.from, leg.to, leg.hits);
      actor.speed = 0;
      if (stale()) return;
    }
    pushing = null;
    actor.push = 0;
  } else {
    for (const leg of legs) {
      const a = spot(leg.from);
      const b = spot(leg.to);
      const start = new THREE.Vector3(a.x, 0, a.z);
      const end = new THREE.Vector3(b.x, 0, b.z);
      const dir = end.clone().sub(start).normalize();
      sounds.play('slide', 0.7, GLIDE_MS / 1000);
      const marks = leg.hits.map((sq) => ({ at: hitAt(leg.from, leg.to, sq, TILE, RADIUS * 2 * 0.95), sq, done: false }));
      await tween(GLIDE_MS, (t) => {
        const k = glide(t);
        piece.position.lerpVectors(start, end, k);
        for (const m of marks) {
          if (!m.done && k >= m.at) {
            m.done = true;
            const victim = pieces.get(m.sq);
            if (victim) {
              pieces.delete(m.sq);
              knock(victim, dir);
            }
          }
        }
      });
      if (stale()) return;
    }
  }
  const to = path[path.length - 1];
  const { x, z } = spot(to);
  piece.position.set(x, 0, z);
  piece.rotation.set(0, 0, 0);
  piece.userData.square = to;
  // Anything the line was meant to take and has not hit yet.
  for (const sq of tookSquares) {
    const victim = pieces.get(sq);
    if (victim) {
      pieces.delete(sq);
      knock(victim, new THREE.Vector3(Math.sign(x) || 1, 0, 0));
    }
  }
  pieces.set(to, piece);
  if (move.crowned) await crownOnBoard(piece);
  else sounds.play('place', 0.6);
  actor.player.react(move.took?.length ? 'cheer' : 'hop');
  if (walkOn) {
    const moveNo = (homeWalks.get(actor) ?? 0) + 1;
    homeWalks.set(actor, moveNo);
    void wait(move.took?.length ? 1200 : 500).then(() => {
      if (homeWalks.get(actor) === moveNo) void walk(actor, actor.home.x, actor.home.z);
    });
  }
}

// ---- the loop -----------------------------------------------------------------------

const clock = new THREE.Clock();
let framesDrawn = 0;
/** Advance everything by `dt` seconds and draw a frame. */
function tick(dt: number): void {
  for (const [actor, goal] of walking) {
    const left = goal.length - goal.travelled;
    if (left < 0.02) {
      walking.delete(actor);
      actor.speed = 0;
      goal.done();
      continue;
    }
    const stopping = Math.sqrt(2 * WALK_ACCEL * left);
    goal.speed = Math.min(WALK_SPEED, stopping, goal.speed + WALK_ACCEL * dt);
    goal.travelled = Math.min(goal.length, goal.travelled + Math.max(goal.speed, 0.3) * dt);
    const at = goal.path.getPointAt(goal.travelled / goal.length);
    const ahead = goal.path.getPointAt(Math.min(1, (goal.travelled + 0.3) / goal.length));
    const walked = (stride.get(actor) ?? 0) + at.distanceTo(actor.player.root.position);
    if (walked > 0.55) sounds.play('step');
    stride.set(actor, walked > 0.55 ? 0 : walked);
    actor.player.root.position.set(at.x, 0, at.z);
    actor.speed = goal.speed / WALK_SPEED;
    if (ahead.distanceToSquared(at) > 1e-6) actor.player.face(ahead.x, ahead.z, dt);
  }
  for (const actor of Object.values(actors)) {
    if (!walking.has(actor) && actor.speed === 0 && actor.push === 0) actor.player.face(0, 0, dt * 0.5);
    actor.player.update(dt, actor.speed, 0, 0, actor.push);
  }
  moveFlyers(dt);
  // The flat board draws nothing here: the 3D table rests until it is shown again.
  if (mode === '3d') {
    controls.update();
    pin.frame();
    renderer.render(scene, camera);
  }
  if (++framesDrawn === 2) document.getElementById('boot')?.remove();
}
/** One frame that throws must not stop the board (aisuka M198). */
function startFrames(): void {
  everyFrame(() => tick(Math.min(clock.getDelta(), 0.25)));
}

function resize(): void {
  const { clientWidth: w, clientHeight: h } = canvas.parentElement!;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  fitCamera();
  drawFlat();
}
window.addEventListener('resize', resize);

// ---- the game -------------------------------------------------------------------

const status = document.querySelector<HTMLElement>('#status')!;
const history = document.querySelector<HTMLElement>('#moves')!;
let state: GameState | null = null;
let busy = false;
let selected: number | null = null;
const marks: THREE.Mesh[] = [];

const markMat = new THREE.MeshBasicMaterial({ color: css('--accent', '#d6d7dc'), transparent: true, opacity: 0.55 });
function clearMarks(): void {
  marks.forEach((m) => scene.remove(m));
  marks.length = 0;
}
function mark(square: number, size: number): void {
  const ring = new THREE.Mesh(new THREE.RingGeometry(size * 0.7, size, 32), markMat);
  const { x, z } = spot(square);
  ring.rotation.x = -Math.PI / 2;
  ring.position.set(x, 0.01, z);
  marks.push(ring);
  scene.add(ring);
}

/** How to tap is said until the person's first move; after it the words stay short (M446). */
function yourMoveWords(mustTake: boolean | undefined): string {
  if (mode === 'flat' && !state?.moves.some((move) => move.by !== 'her')) return mustTake ? 'Your move: you must take; tap a piece, then a lit square' : 'Your move: tap a piece, then a lit square';
  return mustTake ? 'Your move: you must take' : 'Your move';
}

function showStatus(): void {
  if (!state) return;
  const playing = state.moves.length > 0 && !state.result;
  document.body.classList.toggle('playing', playing);
  if (!playing) quit.open(false);
  const yourTurn = state.white_to_move !== state.her_white;
  status.textContent = state.result
    ? text(state.result)
    : busy
      ? '…'
      : yourTurn
        ? text(yourMoveWords(state.must_take))
        : text('Thinking…');
  // Said plainly when the engine had to move for her (roadmap 6.5.5).
  const hers = [...state.moves].reverse().find((m) => m.by === 'her');
  if (hers?.engine && !state.result) status.textContent += ' · ' + text('The engine made this move');
  drawMoves(state.moves);
  showLead();
  drawPlayers();
  drawFlat();
}

/** The move list, the newest marked and always in sight. */
let movesDrawn = '';
function drawMoves(moves: Move[]): void {
  const drawn = moves.map((m) => m.san).join(' ');
  if (drawn === movesDrawn) return;
  movesDrawn = drawn;
  history.innerHTML = '';
  for (const move of listMoves(moves)) {
    const item = document.createElement('li');
    if (move.number !== null) {
      const number = document.createElement('i');
      number.textContent = `${move.number}.`;
      item.append(number);
    }
    const name = document.createElement('span');
    name.textContent = move.san;
    item.append(name);
    history.append(item);
  }
  showNewestMove();
}
function showNewestMove(): void {
  history.scrollTo({ left: history.scrollWidth, top: history.scrollHeight });
}

/** The two players: who they are, the pieces they took and how many pieces they are ahead. */
function drawPlayers(): void {
  if (!state) return;
  const personWhite = !state.her_white;
  const left = piecesLeft(state.squares, personWhite);
  const ahead = left.mine - left.theirs;
  const herName = state.her_name || (window.aiko.character?.body === false ? 'Jarvis' : 'Companion');
  drawPlayer('#her', text(herName), takenBy(state.moves, 'her'), personWhite ? 'w' : 'b', -ahead);
  drawPlayer('#you', text('You'), takenBy(state.moves, 'you'), personWhite ? 'b' : 'w', ahead);
}

/** One row: `colour` is the colour of the pieces this player took. */
function drawPlayer(row: string, name: string, taken: number, colour: string, ahead: number): void {
  const part = (css: string) => document.querySelector<HTMLElement>(`${row} ${css}`)!;
  part('.name').textContent = name;
  part('.taken').innerHTML = `<i class="${colour}"></i>`.repeat(taken);
  part('.ahead').textContent = ahead > 0 ? `+${ahead}` : '';
}

// ---- the «who is winning» bar and the flat board (roadmap 6.5.7) --------------------

const lead = document.querySelector<HTMLDivElement>('#lead')!;
const flat = document.querySelector<HTMLDivElement>('#flat')!;
const ui = document.querySelector<HTMLDivElement>('#ui')!;
/** A wide screen: the panels stand beside the board (the same query is in index.html). */
const wide = window.matchMedia('(min-width: 900px) and (orientation: landscape)');
/** The wooden frame round the flat board, px. */
const FRAME = 8;

/** Whether the «who is winning» bar is shown (the plugin keeps the choice). */
let barOn = true;

/** Pieces left on each side, yours on the left: the numbers she is told. */
function showLead(): void {
  if (!state) return;
  lead.hidden = !barOn;
  if (!barOn) return;
  const numbers = piecesLeft(state.squares, !state.her_white);
  lead.classList.toggle('white', !state.her_white);
  lead.classList.toggle('black', state.her_white);
  drawLead(lead, numbers.mine, numbers.theirs, text('Pieces left: yours {mine}, hers {theirs}', numbers));
}

/** The room for the flat board: all of its side on a wide screen, else what the other rows leave. */
function flatRoom(): { width: number; height: number } {
  const style = getComputedStyle(ui);
  const px = (value: string) => parseFloat(value) || 0;
  if (wide.matches) return { width: flat.clientWidth - 2 * FRAME, height: flat.clientHeight - 2 * FRAME };
  const height = ui.clientHeight - px(style.paddingTop) - px(style.paddingBottom) - 2 * FRAME;
  const rows = ([...ui.children] as HTMLElement[]).filter((row) => row !== flat && row.offsetParent);
  const others = rows.reduce((sum, row) => sum + row.offsetHeight + px(style.rowGap), 0);
  return { width: ui.clientWidth - px(style.paddingLeft) - px(style.paddingRight), height: height - others };
}

/** What the flat board was last drawn from: the poll brings the same state every 1.5 s. */
let flatDrawn = '';

function drawFlat(): void {
  if (mode !== 'flat' || !state) {
    ui.style.removeProperty('--board');
    flat.innerHTML = '';
    flatDrawn = '';
    return;
  }
  const room = flatRoom();
  const size = squareSize(room.width, room.height);
  // The rows above and under the board are as wide as it is.
  ui.style.setProperty('--board', `${size * 8}px`);
  // Drawn again only when something on it changed: a square rebuilt under a
  // finger between its press and its release would lose the tap.
  const drawn = JSON.stringify([size, state.squares, state.legal, state.moves.length, state.result, state.her_white, selected, busy]);
  if (drawn === flatDrawn && flat.firstChild) return;
  flatDrawn = drawn;
  flat.innerHTML = '';
  const personWhite = !state.her_white;
  const yourTurn = !state.result && !busy && state.white_to_move !== state.her_white;
  const legal = yourTurn ? state.legal : [];
  const can = movable(legal);
  const to = targets(legal, selected);
  const last = lastMoveSquares(state.moves);
  const grid = document.createElement('div');
  grid.className = 'grid';
  grid.style.gridTemplateColumns = `repeat(8, ${size}px)`;
  grid.style.gridTemplateRows = `repeat(8, ${size}px)`;
  displayOrder(personWhite).forEach((square, i) => {
    const dark = isDark(square);
    const node = document.createElement(dark ? 'button' : 'span');
    node.className = 'sq';
    node.dataset.square = String(square);
    const name = String.fromCharCode(97 + (square % 8)) + String(Math.floor(square / 8) + 1);
    if (dark) node.classList.add('dark');
    if (last.has(square)) node.classList.add('last');
    // The letters along the bottom row, the numbers down the left column.
    if (i >= 56) node.append(coord('file', name[0]));
    if (i % 8 === 0) node.append(coord('rank', name.slice(1)));
    const code = state!.squares[square];
    if (code) {
      const piece = document.createElement('i');
      piece.className = `piece ${code === 'w' || code === 'W' ? 'w' : 'b'}${code === 'W' || code === 'B' ? ' king' : ''}`;
      node.append(piece);
    }
    if (selected === square) node.classList.add('picked');
    else if (selected === null && can.has(square)) node.classList.add('can');
    if (to.has(square)) node.classList.add('to');
    if (node instanceof HTMLButtonElement) {
      node.type = 'button';
      node.dataset.noRipple = '';
      node.setAttribute('aria-label', name);
      node.disabled = !(can.has(square) || to.has(square));
      node.addEventListener('click', () => {
        sounds.unlock();
        tapSquare(square);
      });
    }
    grid.append(node);
  });
  flat.append(grid);
}

function coord(kind: string, value: string): HTMLSpanElement {
  const mark = document.createElement('span');
  mark.className = `coord ${kind}`;
  mark.textContent = value;
  return mark;
}

const replay = new Replay<Move>({
  animate: async (move) => {
    // The flat board shows the move at once: no walk, no push, only the sound.
    if (mode === 'flat') {
      sounds.play(move.took?.length ? 'bump' : move.crowned ? 'crown' : 'place', 0.7);
      return;
    }
    if (move.by === 'her') await wait(THINK_MS[0] + Math.random() * (THINK_MS[1] - THINK_MS[0]));
    await animateMove(move.by === 'her' ? actors.her : actors.you, move);
  },
  setBoard,
  limitMs: MOVE_LIMIT_MS,
  // Cut short: everyone stands still; the board is set next.
  cutShort: () => {
    stopWalks();
    for (const actor of Object.values(actors)) actor.push = 0;
    boardEpoch += 1;
  },
});

async function apply(next: GameState, ticket = replay.ticket()): Promise<void> {
  if (next.error && !next.squares) return;
  const fresh = !state || next.her_white !== state.her_white;
  const ended = !!next.result && state?.result !== next.result;
  state = next;
  if (typeof next.walk === 'boolean' && next.walk !== walkOn) {
    walkOn = next.walk;
    showWalk();
  }
  if (typeof next.sound === 'boolean' && next.sound !== sounds.on) {
    sounds.on = next.sound;
    showSound();
  }
  if (typeof next.bar === 'boolean' && next.bar !== barOn) {
    barOn = next.bar;
    showBarSwitch();
  }
  if (fresh) placeHomes(next.her_white);
  const shown = replay.apply({ moves: next.moves, squares: next.squares, fresh }, ticket);
  busy = replay.busy;
  showStatus();
  await shown;
  busy = replay.busy;
  if (ended && !fresh && state === next) celebrate(next.result);
  showStatus();
}

function celebrate(result: string): void {
  if (result === 'draw') {
    actors.her.player.react('hop');
    actors.you.player.react('hop');
    return;
  }
  const herWin = result.startsWith('she won');
  sounds.play(herWin ? 'lose' : 'win');
  (herWin ? actors.her : actors.you).player.react('cheer');
  (herWin ? actors.you : actors.her).player.react('sad');
}

async function refresh(): Promise<void> {
  try {
    const ticket = replay.ticket();
    await apply((await window.aiko.call({ op: 'state' })) as unknown as GameState, ticket);
  } catch {
    // Core away: try again on the next tick.
  }
}

const pointer = new THREE.Vector2();
const ray = new THREE.Raycaster();
canvas.addEventListener('pointerup', (event) => {
  if (mode !== '3d') return;
  if (pin.wasTurn(event)) return;
  const box = canvas.getBoundingClientRect();
  pointer.set(((event.clientX - box.left) / box.width) * 2 - 1, -((event.clientY - box.top) / box.height) * 2 + 1);
  ray.setFromCamera(pointer, camera);
  const hit = ray.intersectObjects([...pieces.values(), ...tiles], true)[0];
  if (!hit) return;
  let node: THREE.Object3D | null = hit.object;
  while (node && node.userData.square === undefined) node = node.parent;
  if (!node) return;
  tapSquare(node.userData.square as number);
});

/**
 * A tap on a square, on either view: a piece that can move is picked (its
 * squares light up), a lit square plays the move, anything else drops it.
 */
function tapSquare(square: number): void {
  if (!state || busy || state.result || state.white_to_move === state.her_white) return;
  const starts = (m: string, sq: number) => pathOf(m)[0] === sq;
  if (selected !== null) {
    const from = selected;
    // Lines from the chosen piece that end on the tapped square; the longest capture if several.
    const uci = chooseMove(state.legal, from, square);
    clearMarks();
    selected = null;
    drawFlat();
    if (uci) {
      const ticket = replay.ticket();
      // An answer that fails or never comes leaves nothing pending: the poll goes on.
      void window.aiko
        .call({ op: 'move', uci })
        .then((next) => apply(next as unknown as GameState, ticket))
        .catch(() => refresh());
      return;
    }
    if (from === square) return;
  }
  const mine = state.legal.filter((m) => starts(m, square));
  if (!mine.length) return;
  selected = square;
  mark(square, 0.6);
  for (const m of mine) mark(pathOf(m).at(-1)!, 0.36);
  drawFlat();
}

// ---- «2D / 3D» ------------------------------------------------------------------------

const viewButton = document.querySelector<HTMLButtonElement>('#view')!;
drawViewButton(viewButton, mode, text);
viewButton.addEventListener('click', () => {
  sounds.unlock();
  mode = switchView('checkers', mode);
  document.body.dataset.view = mode;
  drawViewButton(viewButton, mode, text);
  showStatus();
  resize();
});

// ---- the buttons ------------------------------------------------------------------------

const menu = popup('#more', '#menu');
const start = popup('#new', '#start');
const quit = popup('#resign', '#quit');

/** A button and the small panel it opens; a tap elsewhere or Escape closes it. */
function popup(buttonId: string, panelId: string): { open(on: boolean): void } {
  const button = document.querySelector<HTMLButtonElement>(buttonId)!;
  const panel = document.querySelector<HTMLElement>(panelId)!;
  const open = (on: boolean) => {
    panel.classList.toggle('open', on);
    button.setAttribute('aria-expanded', String(on));
  };
  button.addEventListener('click', () => open(!panel.classList.contains('open')));
  document.addEventListener('pointerdown', (event) => {
    const at = event.target as Node;
    if (!panel.contains(at) && !button.contains(at)) open(false);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') open(false);
  });
  return { open };
}

// She points at a place in the page (SDK 1.16): one inside a closed panel opens it.
window.addEventListener('message', (event) => {
  if (event.source !== window.parent || event.data?.aikoApp !== 'highlight') return;
  const place = document.querySelector(`[data-aiko="${CSS.escape(String(event.data.place))}"]`);
  menu.open(!!place?.closest('#menu'));
  start.open(!!place?.closest('#start'));
});

/** A switch in the menu: its name, and whether it is on. */
function toggle(selector: string, name: string, press: () => void): (on: boolean) => void {
  const button = document.querySelector<HTMLButtonElement>(selector)!;
  button.querySelector('span')!.textContent = text(name);
  button.addEventListener('click', press);
  return (on) => button.setAttribute('aria-checked', String(on));
}

function showWalk(): void {
  setWalk(walkOn);
}
const setWalk = toggle('[data-walk]', 'Animations', () => {
  walkOn = !walkOn;
  showWalk();
  void window.aiko.call({ op: 'settings', walk: walkOn });
});
showWalk();

function showSound(): void {
  setSound(sounds.on);
}
const setSound = toggle('[data-sound]', 'Sound', () => {
  sounds.on = !sounds.on;
  showSound();
  sounds.unlock();
  if (sounds.on) sounds.play('place');
  void window.aiko.call({ op: 'settings', sound: sounds.on });
});
showSound();
// Audio may start only after a tap.
window.addEventListener('pointerdown', () => sounds.unlock());

function showBarSwitch(): void {
  setBar(barOn);
  showLead();
  drawFlat();
}
const setBar = toggle('[data-bar]', 'Who is winning', () => {
  barOn = !barOn;
  showBarSwitch();
  void window.aiko.call({ op: 'settings', bar: barOn });
});
showBarSwitch();

const newButton = document.querySelector<HTMLButtonElement>('#new')!;
newButton.textContent = text('New game');
document.querySelector('#start h2')!.textContent = text('Which side do you play?');
const ending = document.querySelector<HTMLElement>('#start p')!;
ending.textContent = text('The game on the board will end');
newButton.addEventListener('click', () => {
  // Said only when there is a game to lose.
  ending.hidden = !state?.moves.length || !!state.result;
});
// Resigning ends the game at once, so it asks first (owner, 2026-12-28).
const resignButton = document.querySelector<HTMLButtonElement>('#resign')!;
resignButton.title = text('Resign');
resignButton.setAttribute('aria-label', resignButton.title);
document.querySelector('#quit h2')!.textContent = text('Resign this game?');
document.querySelector('#quit p')!.textContent = text('It will count as your loss');
const stayButton = document.querySelector<HTMLButtonElement>('[data-stay]')!;
stayButton.textContent = text('Keep playing');
stayButton.addEventListener('click', () => quit.open(false));
const resignNow = document.querySelector<HTMLButtonElement>('[data-resign]')!;
resignNow.textContent = text('Resign');
resignNow.addEventListener('click', () => {
  quit.open(false);
  clearMarks();
  selected = null;
  const ticket = replay.ticket();
  void window.aiko
    .call({ op: 'resign' })
    .then((next) => apply(next as unknown as GameState, ticket))
    .catch(() => refresh());
});
const moreButton = document.querySelector<HTMLButtonElement>('#more')!;
moreButton.title = text('Settings');
moreButton.setAttribute('aria-label', moreButton.title);
history.setAttribute('aria-label', text('Moves'));
const orb = window.aiko.character;
if (orb && !orb.body) {
  const face = document.querySelector<HTMLElement>('#her .face')!;
  face.classList.add('orb');
  if (orb.orb) face.style.setProperty('--orb', orb.orb);
}

for (const button of document.querySelectorAll<HTMLButtonElement>('[data-new]')) {
  const white = button.dataset.new === 'white';
  button.innerHTML = `<i class="${white ? 'w' : 'b'}"></i>`;
  button.append(text(white ? 'White' : 'Black'));
  button.addEventListener('click', () => {
    if (busy) return;
    start.open(false);
    clearMarks();
    selected = null;
    const ticket = replay.ticket();
    void window.aiko
      .call({ op: 'new', person_plays: button.dataset.new })
      .then((next) => {
        state = null;
        return apply(next as unknown as GameState, ticket);
      })
      .catch(() => refresh());
  });
}

placeHomes(true);
resize();
if (typeof ResizeObserver !== 'undefined') {
  const watch = new ResizeObserver(() => {
    drawFlat();
    showNewestMove();
  });
  for (const row of ui.children) if (row !== flat) watch.observe(row);
}
startFrames();
void refresh();
setInterval(() => void refresh(), POLL_MS);
