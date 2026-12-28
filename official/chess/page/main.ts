/**
 * The chess app inside the Aiko app: a 3D board where two little players,
 * her and the person, walk up to a piece, lift it over their heads, carry it
 * and set it down. The game itself lives in the chess plugin on Core
 * (`official/chess/server`); this page shows it and sends the
 * person's moves with `aiko.call`.
 *
 * «2D / 3D» (roadmap 6.5.7): a phone held upright starts on the flat board,
 * seen from above with squares a finger can hit (tap a piece, then a lit
 * square); a tablet and a PC start in 3D. The choice is kept per device.
 *
 * Around the board (chess 2.0): whose move it is and «2D / 3D» on top, the
 * players with what they have taken, the «who is winning» bar, the move list,
 * and «New game», «Turn» and a menu of switches. On an upright screen they
 * stand above and under the board, on a wide one in a panel beside it.
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

import { makePiece } from './pieces';
import type { Kind } from './pieces';
import { route } from './path';
import type { Obstacle } from './path';
import { fitBoard } from './fit';
import { lightPlan } from './lights';
import { addLights } from './lamps';
import { Replay } from './replay';
import { everyFrame } from './loop';
import { legsOf } from './legs';
import type { Leg } from './legs';
import { Sounds } from './sounds';
import { boardPlayers } from './player';
import type { Player } from './player';
import { pinBoard } from './pin.ts';
import { resultKey, text } from './words';
import { listMoves, materialLead, takenBy } from './record.ts';
import { chosenView, drawLead, drawViewButton, switchView, type ViewMode } from '../../_table/view.ts';
import { chooseMove, displayOrder, isDark, isWhitePiece, lastMoveSquares, movable, nameOf, pieceSvg, shares, squareSize, targets } from './flat';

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
  took?: string;
  /** Her brain was out, so the plugin's engine made this move for her. */
  engine?: boolean;
}

interface GameState {
  sound?: boolean;
  squares: string[];
  her_white: boolean;
  white_to_move: boolean;
  check?: boolean;
  walk?: boolean;
  moves: Move[];
  legal: string[];
  result: string;
  /** Why it was a draw: "stalemate" or "material"; missing from an older plugin server. */
  draw?: string;
  error?: string;
  /** Whether the "who is winning" bar is on, and white's chance of winning (0-100). */
  bar?: boolean;
  white_share?: number | null;
  /** The active character's name; '' or missing from an older Core. */
  her_name?: string;
}

let mode: ViewMode = chosenView('chess', window.innerWidth, window.innerHeight);
document.body.dataset.view = mode;

const POLL_MS = 1500;
const WALK_SPEED = 3.2;
/** How fast a player speeds up and slows down, units/s². */
const WALK_ACCEL = 9;
/** How long a piece takes to rise into the hands or come down onto its square, ms. */
const HANDLE_MS = 320;
const GLIDE_MS = 500;
/** How long she thinks before her move, in ms. */
const THINK_MS = [600, 1800];
/**
 * The longest one move may take on the board, ms (castling walks two
 * pieces); past it the move is cut short and the board set, so the board
 * never stops taking taps (M198).
 */
const MOVE_LIMIT_MS = 20000;
/** Extra time a walk or a carry gets past its own length before it ends by itself, ms. */
const SLACK_MS = 1500;

/** Whether the players walk and carry the pieces (the plugin keeps the choice). */
let walkOn = true;
/** Knocks, cracks and chimes; their own switch, kept by the plugin. */
const sounds = new Sounds();
/** Distance each player has walked since their last footstep. */
const stride = new Map<unknown, number>();

const css = (name: string, fallback: string) =>
  getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;

// ---- scene ------------------------------------------------------------------------

const canvas = document.querySelector<HTMLCanvasElement>('#board')!;
/** A tablet or phone: fewer pixels and a smaller shadow map (lights.ts, M168). */
const mobile = window.matchMedia?.('(pointer: coarse)').matches ?? false;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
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
controls.target.set(0, 0, 0);

// Lit from over the person's shoulder, a soft fill, a rim from the far side
// to outline the players, in the theme's key (lights.ts, M168).
const applyLights = addLights(scene, renderer, () => css('--ground', '#0e0f11'), mobile);
applyLights(1);

// The board: 64 tiles in a dark frame, on a low plinth.
// Squares are wider than a piece's foot, so the pieces have room around them.
const TILE = 1.35;
const HALF = TILE * 4;
/** The view stays put until the person asks to turn the board. */
const pin = pinBoard({
  game: 'chess',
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
/** How far the camera stands from the board on a wide screen. */
const DEFAULT_DISTANCE = Math.hypot(2.2, 8.6, 11.5 - 1.4);
/** The farthest the camera backs off to fit the board on a narrow screen. */
const FIT_MAX_DISTANCE = 40;

/** Wood grain drawn on a canvas: streaks of a lighter and darker tone. */
function grain(base: string, streak: string, seed: number): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 256;
  const g = canvas.getContext('2d')!;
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
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}
const light = new THREE.MeshStandardMaterial({ map: grain('#d9b07a', '#a8763f', 7), roughness: 0.5 });
const dark = new THREE.MeshStandardMaterial({ map: grain('#6e4326', '#3f2414', 11), roughness: 0.45 });
const tiles: THREE.Mesh[] = [];
const tileGeo = new THREE.BoxGeometry(TILE, 0.12, TILE);
for (let rank = 0; rank < 8; rank++) {
  for (let file = 0; file < 8; file++) {
    const tile = new THREE.Mesh(tileGeo, (rank + file) % 2 === 0 ? dark : light);
    const { x, z } = spot(rank * 8 + file);
    tile.position.set(x, -0.06, z);
    tile.receiveShadow = true;
    tile.userData.square = rank * 8 + file;
    tiles.push(tile);
    scene.add(tile);
  }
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

// Polished stone pieces, and the darker stone of their carved details.
const ivory = new THREE.MeshPhysicalMaterial({ color: '#ebe3d2', roughness: 0.32, clearcoat: 0.5 });
const ebony = new THREE.MeshPhysicalMaterial({ color: '#2d2724', roughness: 0.28, clearcoat: 0.7 });
const ivoryCut = new THREE.MeshStandardMaterial({ color: '#7a6d5e', roughness: 0.6 });
const ebonyCut = new THREE.MeshStandardMaterial({ color: '#0f0d0c', roughness: 0.6 });

// Where a square is: a1 is 0, h8 is 63; white's side is +z.
function spot(square: number): { x: number; z: number } {
  return { x: ((square % 8) - 3.5) * TILE, z: (3.5 - Math.floor(square / 8)) * TILE };
}
const squareOf = (name: string) => name.charCodeAt(0) - 97 + (Number(name[1]) - 1) * 8;

// ---- players ------------------------------------------------------------------

// Her mini self (her own VRM once it has come), or a floating orb for a character with no body.
const { her, you } = boardPlayers(window.aiko);
scene.add(her.root, you.root);

interface Actor {
  player: Player;
  home: THREE.Vector3;
  speed: number;
  lift: number;
  bend: number;
}
const actors = { her: { player: her, home: new THREE.Vector3(), speed: 0, lift: 0, bend: 0 }, you: { player: you, home: new THREE.Vector3(), speed: 0, lift: 0, bend: 0 } };

function placeHomes(herWhite: boolean): void {
  const side = (white: boolean) => (white ? HALF + 1.2 : -HALF - 1.2);
  actors.her.home.set(1.6, 0, side(herWhite));
  actors.you.home.set(-1.6, 0, side(!herWhite));
  for (const actor of Object.values(actors)) {
    actor.player.root.position.copy(actor.home);
    actor.player.root.rotation.y = actor.home.z > 0 ? Math.PI : 0;
  }
  // The person looks from their own side, and the light comes from there.
  const z = herWhite ? -11.5 : 11.5;
  applyLights(herWhite ? -1 : 1);
  camera.position.set(2.2, 8.6, z);
  // Aim a little toward the person so their own player stays in view.
  controls.target.set(0, 0, herWhite ? -1.4 : 1.4);
  personSide = herWhite ? -1 : 1;
  fitCamera();
}

/** Which side of the board the person sits on: 1 at +z, -1 at -z. */
let personSide = 1;

/** The whole board on screen, whatever the screen's shape (fit.ts, M67). */
function fitCamera(): void {
  // The squares plus a little of the frame; the farthest the fit goes is
  // also how far the person may zoom out.
  fitBoard(camera, controls.target, {
    half: HALF + 0.3,
    minDistance: DEFAULT_DISTANCE,
    maxDistance: FIT_MAX_DISTANCE,
    baseFov: BASE_FOV,
  });
  controls.maxDistance = Math.max(24, camera.position.distanceTo(controls.target) + 4);
  pin.fitted(personSide);
  controls.update();
}

// ---- pieces ---------------------------------------------------------------------

const pieces = new Map<number, THREE.Group>();
/** Counts the times the board was set: a move still being carried from before stops there (M198). */
let boardEpoch = 0;
/** Pieces being taken: off the map, still standing until struck. */
const beingTaken = new Set<THREE.Group>();

function setBoard(squares: string[]): void {
  boardEpoch += 1;
  // A move cut short may leave a piece in a player's hands, not on the scene.
  for (const piece of pieces.values()) piece.removeFromParent();
  for (const actor of Object.values(actors)) actor.player.carrySpot.clear();
  for (const piece of beingTaken) piece.removeFromParent();
  beingTaken.clear();
  pieces.clear();
  // Taken pieces stand behind the board: every piece the game no longer has.
  const want = takenCodes(squares);
  for (const piece of [...taken]) {
    const code = piece.userData.code as string;
    if (want[code]) want[code] -= 1;
    else {
      scene.remove(piece);
      taken.splice(taken.indexOf(piece), 1);
    }
  }
  for (const [code, count] of Object.entries(want)) {
    for (let i = 0; i < count; i += 1) {
      const white = code === code.toUpperCase();
      const piece = makePiece(code.toUpperCase() as Kind, white, white ? ivory : ebony, white ? ivoryCut : ebonyCut);
      piece.userData.white = white;
      piece.userData.code = code;
      toTrophies(piece, false);
    }
  }
  squares.forEach((code, square) => {
    if (!code) return;
    const white = code === code.toUpperCase();
    const piece = makePiece(code.toUpperCase() as Kind, white, white ? ivory : ebony, white ? ivoryCut : ebonyCut);
    const { x, z } = spot(square);
    piece.position.set(x, 0, z);
    piece.userData.square = square;
    piece.userData.white = white;
    piece.userData.code = code;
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

/**
 * What a walker goes round: the pieces standing on the board (not one in a
 * player's hands) and the taken ones lined up behind it.
 */
function obstacles(): Obstacle[] {
  const standing: Obstacle[] = [];
  for (const piece of pieces.values()) if (piece.parent === scene) standing.push({ x: piece.position.x, z: piece.position.z });
  for (const piece of taken) if (piece.parent === scene) standing.push({ x: piece.position.x, z: piece.position.z, r: TILE * 0.36 });
  return standing;
}

/**
 * Walk to a point: straight when nothing is in the way, round the pieces
 * that are (never through one), rounding the corners, speeding up and
 * slowing down like a person.
 */
function walk(actor: Actor, x: number, z: number): Promise<void> {
  const p = actor.player.root.position;
  const corners = route({ x: p.x, z: p.z }, { x, z }, TILE, HALF, obstacles()).map((c) => new THREE.Vector3(c.x, 0, c.z));
  const path = new THREE.CurvePath<THREE.Vector3>();
  if (corners.length < 2) corners.push(new THREE.Vector3(x, 0, z));
  for (let i = 1; i < corners.length; i += 1) {
    const a = corners[i - 1];
    const b = corners[i];
    // Round each turn over a third of a square, still clear of the pieces.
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
    // itself on the spot, so no move waits on it for good (M198).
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
const walking = new Map<Actor, Walk>();
const homeWalks = new Map<Actor, number>();

/** Move a piece smoothly between two points, in an arc. */
function carryTo(piece: THREE.Object3D, end: THREE.Vector3, ms: number, arc: number): Promise<void> {
  const start = piece.position.clone();
  const began = performance.now();
  return new Promise((done) => {
    let over = false;
    const step = () => {
      if (over) return;
      const t = Math.min(1, (performance.now() - began) / ms);
      const ease = t * t * (3 - 2 * t);
      piece.position.lerpVectors(start, end, ease);
      piece.position.y += Math.sin(t * Math.PI) * arc;
      if (t < 1) requestAnimationFrame(step);
      else {
        over = true;
        done();
      }
    };
    requestAnimationFrame(step);
    // No frames (M198): the piece lands anyway.
    setTimeout(() => {
      if (over) return;
      over = true;
      piece.position.copy(end);
      done();
    }, ms + SLACK_MS);
  });
}

/** Where to stand to reach a square: just in front of it, on the walker's side. */
function standBy(actor: Actor, square: number): { x: number; z: number } {
  const { x, z } = spot(square);
  return { x, z: z + Math.sign(actor.home.z) * TILE * 0.5 };
}

/** The board as the page shows it now: each square's piece code, '' if empty. */
function shownSquares(): string[] {
  const squares = Array<string>(64).fill('');
  for (const [square, piece] of pieces) squares[square] = piece.userData.code as string;
  return squares;
}

/**
 * Carry one piece from a square to another. With walking on, the player
 * walks onto the board, lifts the piece over their head, carries it and sets
 * it down; with walking off, it hops across in half a second. Returns
 * whether it took a piece.
 */
async function carryLeg(actor: Actor, leg: Leg): Promise<boolean> {
  const { from, to } = leg;
  const piece = pieces.get(from);
  if (!piece) return false;
  const victim = leg.taken !== null ? pieces.get(leg.taken) : undefined;
  if (victim) {
    pieces.delete(leg.taken!);
    beingTaken.add(victim);
  }
  // Set again meanwhile (a move cut short, a new game): this leg is over.
  const epoch = boardEpoch;
  const stale = () => epoch !== boardEpoch;
  if (walkOn) {
    let target = standBy(actor, from);
    await walk(actor, target.x, target.z);
    if (stale()) return false;
    actor.bend = 1;
    await wait(200);
    if (stale()) return false;
    // The piece rises into the hands as the arms go up.
    actor.player.carrySpot.attach(piece);
    sounds.play('lift');
    actor.bend = 0;
    actor.lift = 1;
    await carryTo(piece, new THREE.Vector3(0, 0, 0), HANDLE_MS, 0.1);
    if (stale()) return false;
    piece.rotation.set(0, piece.rotation.y, 0);
    target = standBy(actor, to);
    await walk(actor, target.x, target.z);
    if (stale()) return false;
    actor.lift = 0;
    scene.attach(piece);
    const { x: tx, z: tz } = spot(to);
    if (victim) {
      // The piece comes down hard on the one it takes, which breaks apart.
      await carryTo(piece, new THREE.Vector3(tx, 1.1, tz), HANDLE_MS, 0.1);
      if (stale()) return false;
      await carryTo(piece, new THREE.Vector3(tx, 0, tz), 140, 0);
      if (stale()) return false;
      shatter(victim);
    } else {
      await carryTo(piece, new THREE.Vector3(tx, 0, tz), HANDLE_MS, 0.15);
      if (stale()) return false;
      sounds.play('place');
    }
  } else {
    sounds.play('lift', 0.6);
    await glide(piece, to);
    if (stale()) return false;
    if (victim) shatter(victim);
    else sounds.play('place');
  }
  const { x, z } = spot(to);
  piece.position.set(x, 0, z);
  piece.rotation.set(0, piece.rotation.y, 0);
  pieces.delete(from);
  pieces.set(to, piece);
  return !!victim;
}

/**
 * Play a move: every leg of it in turn (in castling the king, then the rook,
 * so the rook never waits for the next move: NZ, 2026-12-18), then the
 * player reacts and, with walking on, heads home while the game goes on.
 */
async function animateMove(actor: Actor, move: Move): Promise<void> {
  let took = false;
  const epoch = boardEpoch;
  for (const leg of legsOf(move.uci, shownSquares())) {
    if (await carryLeg(actor, leg)) took = true;
    if (epoch !== boardEpoch) return;
  }
  actor.player.react(took ? 'cheer' : 'hop');
  if (walkOn) {
    // Home again without holding up the game.
    const moveNo = (homeWalks.get(actor) ?? 0) + 1;
    homeWalks.set(actor, moveNo);
    void wait(took ? 1200 : 500).then(() => {
      // Unless a newer move has sent this player off again.
      if (homeWalks.get(actor) === moveNo) void walk(actor, actor.home.x, actor.home.z);
    });
  }
}

/** The piece hops along an arc to its square. */
function glide(piece: THREE.Group, to: number): Promise<void> {
  const start = piece.position.clone();
  const { x, z } = spot(to);
  const end = new THREE.Vector3(x, 0, z);
  const began = performance.now();
  return new Promise((done) => {
    let over = false;
    const step = () => {
      if (over) return;
      const t = Math.min(1, (performance.now() - began) / GLIDE_MS);
      const ease = t * t * (3 - 2 * t);
      piece.position.lerpVectors(start, end, ease);
      piece.position.y = Math.sin(t * Math.PI) * 0.9;
      if (t < 1) requestAnimationFrame(step);
      else {
        over = true;
        done();
      }
    };
    requestAnimationFrame(step);
    // No frames (M198): the piece lands anyway.
    setTimeout(() => {
      if (over) return;
      over = true;
      piece.position.copy(end);
      done();
    }, GLIDE_MS + SLACK_MS);
  });
}

/** Taken pieces, standing in rows behind the side that took them. */
const taken: THREE.Group[] = [];
const shards: { mesh: THREE.Mesh; v: THREE.Vector3; spin: THREE.Vector3; life: number }[] = [];
const shardShape = new THREE.TetrahedronGeometry(0.11);

/**
 * A piece is struck: it bursts into a handful of chips that scatter, bounce
 * on the board and fade, then reappears whole, smaller, among the trophies
 * behind the taker's side (white's side keeps the black pieces it took).
 */
function shatter(piece: THREE.Group): void {
  beingTaken.delete(piece);
  sounds.play('shatter');
  const at = piece.position.clone();
  let material: THREE.Material | null = null;
  piece.traverse((node) => {
    if (!material && (node as THREE.Mesh).isMesh) material = (node as THREE.Mesh).material as THREE.Material;
  });
  for (let i = 0; i < 16; i += 1) {
    const chip = new THREE.Mesh(shardShape, (material as THREE.Material | null)?.clone() ?? undefined);
    (chip.material as THREE.Material).transparent = true;
    const a = Math.random() * Math.PI * 2;
    chip.position.set(at.x + Math.cos(a) * 0.15, 0.2 + Math.random() * 0.9, at.z + Math.sin(a) * 0.15);
    chip.scale.setScalar(0.6 + Math.random() * 0.9);
    chip.castShadow = true;
    scene.add(chip);
    const out = 0.8 + Math.random() * 1.4;
    shards.push({
      mesh: chip,
      v: new THREE.Vector3(Math.cos(a) * out, 1.5 + Math.random() * 2, Math.sin(a) * out),
      spin: new THREE.Vector3(Math.random() * 9, Math.random() * 9, Math.random() * 9),
      life: 1.3,
    });
  }
  scene.remove(piece);
  toTrophies(piece, true);
}

/** Pieces each side has lost: a full set less what is on the board (promotions aside). */
function takenCodes(squares: string[]): Record<string, number> {
  const left: Record<string, number> = { K: 1, Q: 1, R: 2, B: 2, N: 2, P: 8, k: 1, q: 1, r: 2, b: 2, n: 2, p: 8 };
  for (const code of squares) if (code && left[code] !== undefined) left[code] = Math.max(0, left[code] - 1);
  return left;
}

/** Put a taken piece among the trophies behind the side that took it. */
function toTrophies(piece: THREE.Group, pop: boolean): void {
  const white = !!piece.userData.white;
  // The taker's side: white is +z.
  const side = white ? -1 : 1;
  const count = taken.filter((p) => !!p.userData.white === white).length;
  taken.push(piece);
  // Just behind the board's edge, left and right of where the players stand,
  // so both rows stay in view; a second row behind the first.
  const row = Math.floor(count / 8);
  const slot = count % 8;
  const x = (slot < 4 ? -1 : 1) * (HALF - 0.3 - (slot % 4) * 0.7);
  piece.position.set(x, 0, side * (HALF + 0.75 + row * 0.7));
  piece.rotation.set(0, 0, 0);
  if (!pop) {
    piece.scale.setScalar(0.72);
    scene.add(piece);
    return;
  }
  piece.scale.setScalar(0.001);
  void wait(700).then(() => {
    if (!taken.includes(piece)) return;
    scene.add(piece);
    const began = performance.now();
    const grow = () => {
      const t = Math.min(1, (performance.now() - began) / 420);
      // A small overshoot, so it pops into place.
      const k = 1 + 1.7 * Math.pow(t - 1, 3) + 0.7 * Math.pow(t - 1, 2);
      piece.scale.setScalar(Math.max(0.001, 0.72 * k));
      if (t < 1) requestAnimationFrame(grow);
    };
    requestAnimationFrame(grow);
  });
}

function moveShards(dt: number): void {
  for (const shard of [...shards]) {
    shard.life -= dt;
    shard.v.y -= 9.8 * dt;
    shard.mesh.position.addScaledVector(shard.v, dt);
    if (shard.mesh.position.y < 0.05) {
      // Bounce on the board, losing most of the speed.
      shard.mesh.position.y = 0.05;
      shard.v.y = Math.abs(shard.v.y) * 0.3;
      shard.v.x *= 0.6;
      shard.v.z *= 0.6;
      shard.spin.multiplyScalar(0.5);
    }
    shard.mesh.rotation.x += shard.spin.x * dt;
    shard.mesh.rotation.y += shard.spin.y * dt;
    shard.mesh.rotation.z += shard.spin.z * dt;
    (shard.mesh.material as THREE.Material).opacity = Math.min(1, shard.life / 0.5);
    if (shard.life <= 0) {
      scene.remove(shard.mesh);
      (shard.mesh.material as THREE.Material).dispose();
      shards.splice(shards.indexOf(shard), 1);
    }
  }
}

// ---- the loop -----------------------------------------------------------------------

const clock = new THREE.Clock();
function drawFrame(): void {
  // Slow devices still finish a move in time: a long frame moves further.
  const dt = Math.min(clock.getDelta(), 0.25);
  for (const [actor, goal] of walking) {
    const left = goal.length - goal.travelled;
    if (left < 0.02) {
      walking.delete(actor);
      actor.speed = 0;
      goal.done();
      continue;
    }
    // Speed up from a standstill and slow down to stop on the spot.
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
    if (!walking.has(actor) && actor.speed === 0 && actor.lift === 0) {
      actor.player.face(0, 0, dt * 0.5);
    }
    actor.player.update(dt, actor.speed, actor.lift, actor.bend);
  }
  moveShards(dt);
  // The flat board draws nothing here: the 3D table rests until it is shown again.
  if (mode === '3d') {
    controls.update();
    pin.frame();
    renderer.render(scene, camera);
  }
  // The first frames compile the shaders; the spinner goes once the board is up (M106).
  if (++framesDrawn === 2) document.getElementById('boot')?.remove();
}
let framesDrawn = 0;

function resize(): void {
  const { clientWidth: w, clientHeight: h } = canvas.parentElement!;
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  fitCamera();
  drawFlat();
  showNewestMove();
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

function showStatus(): void {
  if (!state) return;
  const playing = state.moves.length > 0 && !state.result;
  document.body.classList.toggle('playing', playing);
  if (!playing) quit.open(false);
  const yourTurn = state.white_to_move !== state.her_white;
  status.textContent = state.result
    ? text(resultKey(state.result, state.draw))
    : busy
      ? '…'
      : yourTurn
        ? text(state.check ? 'Check! Your move' : 'Your move')
        : text('Thinking…');
  // Said plainly when the engine had to move for her (roadmap 6.5.5).
  const hers = [...state.moves].reverse().find((m) => m.by === 'her');
  if (hers?.engine && !state.result) status.textContent += ' · ' + text('The engine made this move');
  drawMoves(state.moves);
  drawPlayers();
  drawFlat();
}

/** The move list, the newest marked and always in sight; `Nf3` shows the knight itself. */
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
    name.setAttribute('aria-label', move.san);
    name.innerHTML = pieceSvg(move.piece);
    name.append(move.rest);
    item.append(name);
    history.append(item);
  }
  showNewestMove();
}
function showNewestMove(): void {
  history.scrollTo({ left: history.scrollWidth, top: history.scrollHeight });
}

/** The two players: who they are, what they have taken, their lead and their chance of winning. */
function drawPlayers(): void {
  if (!state) return;
  const personWhite = !state.her_white;
  const lead = materialLead(state.squares) * (personWhite ? 1 : -1);
  const share = barOn && typeof shownShare === 'number' ? shares(shownShare, personWhite) : null;
  const herName = state.her_name || (window.aiko.character?.body === false ? 'Jarvis' : 'Companion');
  drawPlayer('#her', text(herName), takenBy(state.moves, 'her', !personWhite), -lead, share?.theirs);
  drawPlayer('#you', text('You'), takenBy(state.moves, 'you', personWhite), lead, share?.mine);
}

function drawPlayer(row: string, name: string, taken: string[], lead: number, share?: number): void {
  const part = (css: string) => document.querySelector<HTMLElement>(`${row} ${css}`)!;
  part('.name').textContent = name;
  part('.taken').innerHTML = taken.map(pieceSvg).join('');
  part('.ahead').textContent = lead > 0 ? `+${lead}` : '';
  part('.chance').textContent = share === undefined ? '' : `${share}%`;
}

// ---- the flat board (roadmap 6.5.7) ----------------------------------------------------

const flat = document.querySelector<HTMLDivElement>('#flat')!;
const lead = document.querySelector<HTMLDivElement>('#lead')!;
const ui = document.querySelector<HTMLDivElement>('#ui')!;
/** A wide screen: the panels stand beside the board (the same query is in index.html). */
const wide = window.matchMedia('(min-width: 900px) and (orientation: landscape)');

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
/** The wooden frame round the flat board, px. */
const FRAME = 8;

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
  const yourTurn = !state.result && !busy && state.white_to_move !== state.her_white;
  const legal = yourTurn ? state.legal : [];
  const can = movable(legal);
  const to = targets(legal, selected);
  const last = lastMoveSquares(state.moves);
  const personWhite = !state.her_white;
  const grid = document.createElement('div');
  grid.className = 'grid';
  grid.style.gridTemplateColumns = `repeat(8, ${size}px)`;
  grid.style.gridTemplateRows = `repeat(8, ${size}px)`;
  displayOrder(personWhite).forEach((square, i) => {
    const node = document.createElement('button');
    node.type = 'button';
    node.className = 'sq';
    node.dataset.square = String(square);
    node.dataset.noRipple = '';
    const name = nameOf(square);
    node.setAttribute('aria-label', name);
    if (isDark(square)) node.classList.add('dark');
    if (last.has(square)) node.classList.add('last');
    if (i >= 56) node.append(coord('file', name[0]));
    if (i % 8 === 0) node.append(coord('rank', name.slice(1)));
    const code = state!.squares[square];
    if (code) {
      const piece = document.createElement('span');
      piece.className = 'pc';
      piece.innerHTML = pieceSvg(code);
      node.append(piece);
      // The king in check: the side to move is yours.
      if (state!.check && !state!.result && code.toLowerCase() === 'k' && isWhitePiece(code) === state!.white_to_move) node.classList.add('check');
    }
    if (selected === square) node.classList.add('picked');
    else if (selected === null && can.has(square)) node.classList.add('can');
    if (to.has(square)) node.classList.add('to');
    if (to.has(square) && code) node.classList.add('taking');
    node.disabled = !(can.has(square) || to.has(square) || selected === square);
    node.addEventListener('click', () => {
      sounds.unlock();
      tapSquare(square);
    });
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

/** White's chance as the bar shows it now: the state's own number, once the move has been seen. */
let shownShare: number | null = null;

/** Who is winning (roadmap 6.5.4): your chance fills the bar from the left, in your colour. */
function drawBar(game: GameState): void {
  const share = barOn ? game.white_share : null;
  shownShare = share ?? null;
  lead.hidden = typeof share !== 'number';
  if (typeof share === 'number') {
    const numbers = shares(share, !game.her_white);
    lead.classList.toggle('white', !game.her_white);
    lead.classList.toggle('black', game.her_white);
    drawLead(lead, numbers.mine, numbers.theirs, text('Chance of winning: yours {mine}%, hers {theirs}%', { mine: String(numbers.mine), theirs: String(numbers.theirs) }));
  }
  drawPlayers();
}

/** The move count at which the last check chimed, so a poll does not repeat it. */
let checkShown = -1;

/** The moves shown one by one, in order, whenever the plugin's answers arrive. */
const replay = new Replay<Move>({
  animate: async (move) => {
    // The flat board shows the move at once: no walk, no carry, only the sound.
    if (mode === 'flat') {
      sounds.play(move.took ? 'shatter' : 'place', 0.7);
      return;
    }
    // She takes a moment over her move, as a person would.
    if (move.by === 'her') await wait(THINK_MS[0] + Math.random() * (THINK_MS[1] - THINK_MS[0]));
    await animateMove(move.by === 'her' ? actors.her : actors.you, move);
  },
  setBoard,
  limitMs: MOVE_LIMIT_MS,
  // Cut short: everyone stands still, hands down; the board is set next.
  cutShort: () => {
    stopWalks();
    for (const actor of Object.values(actors)) {
      actor.lift = 0;
      actor.bend = 0;
    }
    boardEpoch += 1;
  },
});

/** Take the game as the plugin has it now; `ticket` orders the answers. */
async function apply(next: GameState, ticket = replay.ticket()): Promise<void> {
  if (next.error && !next.squares) return;
  const fresh = !state || next.her_white !== state.her_white;
  const ended = !!next.result && state?.result !== next.result;
  state = next;
  if (typeof next.walk === 'boolean' && next.walk !== walkOn) {
    walkOn = next.walk;
    showWalk();
  }
  if (typeof next.bar === 'boolean' && next.bar !== barOn) {
    barOn = next.bar;
    showBarSwitch();
    if (!barOn) drawBar(next);
  }
  if (typeof next.sound === 'boolean' && next.sound !== sounds.on) {
    sounds.on = next.sound;
    showSound();
  }
  if (fresh) placeHomes(next.her_white);
  const shown = replay.apply({ moves: next.moves, squares: next.squares, fresh }, ticket);
  busy = replay.busy;
  showStatus();
  await shown;
  busy = replay.busy;
  // After the moves are shown, so the bar never gives a move away early.
  if (state === next) drawBar(next);
  if (ended && !fresh && state === next) celebrate(next.result);
  else if (next.check && !fresh && state === next && next.moves.length !== checkShown) sounds.play('check');
  if (next.check) checkShown = next.moves.length;
  showStatus();
}

/** The end of a game: the winner cheers, the loser hangs their head. */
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
  const name = nameOf;
  if (selected !== null) {
    // A pawn reaching the last rank becomes a queen.
    const uci = chooseMove(state.legal, selected, square);
    clearMarks();
    const from = selected;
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
  const mine = state.legal.filter((m) => m.startsWith(name(square)));
  if (!mine.length) return;
  selected = square;
  mark(square, 0.6);
  mine.forEach((m) => mark(squareOf(m.slice(2, 4)), 0.36));
  drawFlat();
}

// ---- «2D / 3D» ------------------------------------------------------------------------

const viewButton = document.querySelector<HTMLButtonElement>('#view')!;
drawViewButton(viewButton, mode, text);
viewButton.addEventListener('click', () => {
  sounds.unlock();
  mode = switchView('chess', mode);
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

const showWalk = () => setWalk(walkOn);
const setWalk = toggle('[data-walk]', 'Animations', () => {
  walkOn = !walkOn;
  showWalk();
  void window.aiko.call({ op: 'settings', walk: walkOn });
});
showWalk();

const showSound = () => setSound(sounds.on);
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

/** Whether the "who is winning" bar is shown (the plugin keeps the choice). */
let barOn = true;
const showBarSwitch = () => setBar(barOn);
const setBar = toggle('[data-bar]', 'Who is winning', () => {
  barOn = !barOn;
  showBarSwitch();
  if (state) drawBar(state);
  void window.aiko.call({ op: 'settings', bar: barOn }).then((next) => {
    const game = next as unknown as GameState;
    if (state && typeof game.white_share !== 'undefined') {
      state = { ...state, white_share: game.white_share, bar: game.bar };
      drawBar(state);
    }
  });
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
  button.innerHTML = pieceSvg(white ? 'K' : 'k');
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

// From the person's side at once: before the first state arrives the camera
// sat inside the board, and a pawn filled the screen for seconds (M67).
placeHomes(true);
resize();
if (typeof ResizeObserver !== 'undefined') {
  const watch = new ResizeObserver(() => {
    drawFlat();
    showNewestMove();
  });
  for (const row of ui.children) if (row !== flat) watch.observe(row);
}
// One frame that throws must not stop the board (M198).
everyFrame(drawFrame);
void refresh();
setInterval(() => void refresh(), POLL_MS);
