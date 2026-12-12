/**
 * The chess app inside the Aiko app: a 3D board where two little players,
 * her and the person, walk up to a piece, lift it over their heads, carry it
 * and set it down. The game itself lives in the chess plugin on Core
 * (`official/chess/server`); this page shows it and sends the
 * person's moves with `aiko.call`.
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

import { makePiece } from './pieces';
import type { Kind } from './pieces';
import { Player } from './player';
import { text } from './words';

declare global {
  interface Window {
    aiko: {
      call(request: Record<string, unknown>): Promise<Record<string, unknown>>;
      lang: string;
      /** The active character: no body means an orb (Jarvis). */
      character?: { body: boolean; orb: string };
    };
  }
}

interface Move {
  uci: string;
  san: string;
  by: 'her' | 'you';
  took?: string;
}

interface GameState {
  squares: string[];
  her_white: boolean;
  white_to_move: boolean;
  check?: boolean;
  walk?: boolean;
  moves: Move[];
  legal: string[];
  result: string;
  error?: string;
}

const POLL_MS = 1500;
const WALK_SPEED = 3.2;
const GLIDE_MS = 500;
/** How long she thinks before her move, in ms. */
const THINK_MS = [600, 1800];

/** Whether the players walk and carry the pieces (the plugin keeps the choice). */
let walkOn = true;

const css = (name: string, fallback: string) =>
  getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;

// ---- scene ------------------------------------------------------------------------

const canvas = document.querySelector<HTMLCanvasElement>('#board')!;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;

const scene = new THREE.Scene();
scene.background = new THREE.Color(css('--ground', '#0e0f11'));
scene.fog = new THREE.Fog(scene.background as THREE.Color, 22, 46);

const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 100);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.enablePan = false;
controls.minDistance = 6;
controls.maxDistance = 24;
controls.maxPolarAngle = Math.PI * 0.44;
controls.target.set(0, 0, 0);

scene.add(new THREE.HemisphereLight('#f4f1ea', '#2a2a33', 1.1));
const sun = new THREE.DirectionalLight('#fff6e8', 2.2);
sun.position.set(-5, 12, 6);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7 });
sun.shadow.bias = -0.0005;
scene.add(sun);
const rim = new THREE.DirectionalLight('#9fb4ff', 0.6);
rim.position.set(6, 5, -8);
scene.add(rim);

// The board: 64 tiles in a dark frame, on a low plinth.
// Squares are wider than a piece's foot, so the pieces have room around them.
const TILE = 1.35;
const HALF = TILE * 4;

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

// Her mini self, or a floating orb for a character with no body.
const character = window.aiko.character ?? { body: true, orb: '' };
const her = character.body ? new Player('aiko') : new Player({ orb: character.orb || '#4aa3ff' });
const you = new Player({ skin: '#e9c7ad', hair: '#2b2622', top: '#5b6b86', bottom: '#2c2c33', tails: false });
her.root.scale.setScalar(1.9);
you.root.scale.setScalar(1.9);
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
  // The person looks from their own side.
  const z = herWhite ? -11.5 : 11.5;
  camera.position.set(2.2, 8.6, z);
  // Aim a little toward the person so their own player stays in view.
  controls.target.set(0, 0, herWhite ? -1.4 : 1.4);
  controls.update();
}

// ---- pieces ---------------------------------------------------------------------

const pieces = new Map<number, THREE.Group>();

function setBoard(squares: string[]): void {
  for (const piece of pieces.values()) scene.remove(piece);
  pieces.clear();
  squares.forEach((code, square) => {
    if (!code) return;
    const white = code === code.toUpperCase();
    const piece = makePiece(code.toUpperCase() as Kind, white, white ? ivory : ebony, white ? ivoryCut : ebonyCut);
    const { x, z } = spot(square);
    piece.position.set(x, 0, z);
    piece.userData.square = square;
    piece.userData.white = white;
    pieces.set(square, piece);
    scene.add(piece);
  });
}

// ---- animation ------------------------------------------------------------------

const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));

/** Walk to a point, step by step in the render loop. */
function walk(actor: Actor, x: number, z: number): Promise<void> {
  return new Promise((done) => {
    actor.speed = 1;
    walking.set(actor, { x, z, done });
  });
}
const walking = new Map<Actor, { x: number; z: number; done: () => void }>();

/** Where to stand to reach a square: just in front of it, on the walker's side. */
function standBy(actor: Actor, square: number): { x: number; z: number } {
  const { x, z } = spot(square);
  return { x, z: z + Math.sign(actor.home.z) * TILE * 0.5 };
}

/**
 * Play a move. With walking on, the player walks onto the board, lifts the
 * piece over their head, carries it and sets it down (a couple of seconds),
 * then heads home while the game goes on. With walking off, the piece hops
 * across in half a second and the player reacts from home.
 */
async function animateMove(actor: Actor, move: Move): Promise<void> {
  const from = squareOf(move.uci.slice(0, 2));
  const to = squareOf(move.uci.slice(2, 4));
  const piece = pieces.get(from);
  if (!piece) return;
  const victim = pieces.get(to);
  if (walkOn) {
    let target = standBy(actor, from);
    await walk(actor, target.x, target.z);
    actor.bend = 1;
    await wait(220);
    actor.player.carrySpot.attach(piece);
    piece.position.set(0, 0, 0);
    piece.rotation.set(0, piece.rotation.y, 0);
    actor.bend = 0;
    actor.lift = 1;
    await wait(350);
    target = standBy(actor, to);
    await walk(actor, target.x, target.z);
    if (victim) {
      // The taken piece tips over and slides off the board.
      pieces.delete(to);
      knockOff(victim);
    }
    actor.lift = 0;
    await wait(300);
    scene.attach(piece);
  } else {
    if (victim) {
      pieces.delete(to);
      knockOff(victim);
    }
    await glide(piece, to);
  }
  const { x, z } = spot(to);
  piece.position.set(x, 0, z);
  piece.rotation.set(0, piece.rotation.y, 0);
  pieces.delete(from);
  pieces.set(to, piece);
  actor.player.react(victim ? 'cheer' : 'hop');
  if (walkOn) {
    // Home again without holding up the game.
    void wait(victim ? 1200 : 500).then(() => walk(actor, actor.home.x, actor.home.z));
  }
}

/** The piece hops along an arc to its square. */
function glide(piece: THREE.Group, to: number): Promise<void> {
  const start = piece.position.clone();
  const { x, z } = spot(to);
  const end = new THREE.Vector3(x, 0, z);
  const began = performance.now();
  return new Promise((done) => {
    const step = () => {
      const t = Math.min(1, (performance.now() - began) / GLIDE_MS);
      const ease = t * t * (3 - 2 * t);
      piece.position.lerpVectors(start, end, ease);
      piece.position.y = Math.sin(t * Math.PI) * 0.9;
      if (t < 1) requestAnimationFrame(step);
      else done();
    };
    requestAnimationFrame(step);
  });
}

const falling: { piece: THREE.Group; t: number; dir: number }[] = [];
function knockOff(piece: THREE.Group): void {
  falling.push({ piece, t: 0, dir: piece.position.x >= 0 ? 1 : -1 });
}

// ---- the loop -----------------------------------------------------------------------

const clock = new THREE.Clock();
function frameLoop(): void {
  // Slow devices still finish a move in time: a long frame moves further.
  const dt = Math.min(clock.getDelta(), 0.25);
  for (const [actor, goal] of walking) {
    const p = actor.player.root.position;
    const dx = goal.x - p.x;
    const dz = goal.z - p.z;
    const left = Math.hypot(dx, dz);
    if (left < 0.04) {
      walking.delete(actor);
      actor.speed = 0;
      goal.done();
      continue;
    }
    const step = Math.min(left, WALK_SPEED * dt);
    p.x += (dx / left) * step;
    p.z += (dz / left) * step;
    actor.player.face(goal.x, goal.z, dt);
  }
  for (const actor of Object.values(actors)) {
    if (!walking.has(actor) && actor.speed === 0 && actor.lift === 0) {
      actor.player.face(0, 0, dt * 0.5);
    }
    actor.player.update(dt, actor.speed, actor.lift, actor.bend);
  }
  for (const fall of [...falling]) {
    fall.t += dt;
    fall.piece.rotation.z = -fall.dir * Math.min(Math.PI / 2, fall.t * 4);
    fall.piece.position.x += fall.dir * dt * 3;
    if (Math.abs(fall.piece.position.x) > HALF + 0.5) fall.piece.position.y -= dt * 4;
    if (fall.t > 1.6) {
      scene.remove(fall.piece);
      falling.splice(falling.indexOf(fall), 1);
    }
  }
  controls.update();
  renderer.render(scene, camera);
  requestAnimationFrame(frameLoop);
}

function resize(): void {
  const { clientWidth: w, clientHeight: h } = canvas.parentElement!;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);

// ---- the game -------------------------------------------------------------------

const status = document.querySelector<HTMLElement>('#status')!;
const history = document.querySelector<HTMLElement>('#moves')!;
let state: GameState | null = null;
let shownMoves = 0;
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
  const yourTurn = state.white_to_move !== state.her_white;
  status.textContent = state.result
    ? text(state.result)
    : busy
      ? '…'
      : yourTurn
        ? text(state.check ? 'Check! Your move' : 'Your move')
        : text('Thinking…');
  history.textContent = state.moves.slice(-8).map((m) => m.san).join('  ');
}

async function apply(next: GameState): Promise<void> {
  if (next.error && !next.squares) return;
  const fresh = !state || next.moves.length < shownMoves || next.her_white !== state.her_white;
  const ended = !!next.result && state?.result !== next.result;
  state = next;
  if (typeof next.walk === 'boolean' && next.walk !== walkOn) {
    walkOn = next.walk;
    showWalk();
  }
  if (fresh) {
    placeHomes(next.her_white);
    setBoard(next.squares);
    shownMoves = next.moves.length;
    showStatus();
    return;
  }
  if (next.moves.length > shownMoves && !busy) {
    busy = true;
    showStatus();
    for (const move of next.moves.slice(shownMoves)) {
      // She takes a moment over her move, as a person would.
      if (move.by === 'her') await wait(THINK_MS[0] + Math.random() * (THINK_MS[1] - THINK_MS[0]));
      await animateMove(move.by === 'her' ? actors.her : actors.you, move);
      shownMoves += 1;
    }
    // Castling, en passant and promotion: the board as the game has it.
    setBoard(state.squares);
    busy = false;
  }
  if (ended && !fresh) celebrate(next.result);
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
  (herWin ? actors.her : actors.you).player.react('cheer');
  (herWin ? actors.you : actors.her).player.react('sad');
}

async function refresh(): Promise<void> {
  try {
    await apply((await window.aiko.call({ op: 'state' })) as unknown as GameState);
  } catch {
    // Core away: try again on the next tick.
  }
}

const pointer = new THREE.Vector2();
const ray = new THREE.Raycaster();
canvas.addEventListener('pointerup', (event) => {
  if (!state || busy || state.result || state.white_to_move === state.her_white) return;
  const box = canvas.getBoundingClientRect();
  pointer.set(((event.clientX - box.left) / box.width) * 2 - 1, -((event.clientY - box.top) / box.height) * 2 + 1);
  ray.setFromCamera(pointer, camera);
  const hit = ray.intersectObjects([...pieces.values(), ...tiles], true)[0];
  if (!hit) return;
  let node: THREE.Object3D | null = hit.object;
  while (node && node.userData.square === undefined) node = node.parent;
  if (!node) return;
  const square = node.userData.square as number;
  const name = (sq: number) => String.fromCharCode(97 + (sq % 8)) + (Math.floor(sq / 8) + 1);
  if (selected !== null) {
    const options = state.legal.filter((m) => m.startsWith(name(selected!) + name(square)));
    // A pawn reaching the last rank becomes a queen.
    const uci = options.find((m) => m.length === 4 || m.endsWith('q'));
    clearMarks();
    const from = selected;
    selected = null;
    if (uci) {
      void window.aiko.call({ op: 'move', uci }).then((next) => apply(next as unknown as GameState));
      return;
    }
    if (from === square) return;
  }
  const mine = state.legal.filter((m) => m.startsWith(name(square)));
  if (!mine.length) return;
  selected = square;
  mark(square, 0.6);
  mine.forEach((m) => mark(squareOf(m.slice(2, 4)), 0.36));
});

const walkButton = document.querySelector<HTMLButtonElement>('[data-walk]')!;
function showWalk(): void {
  walkButton.textContent = text(walkOn ? 'Animations: on' : 'Animations: off');
  walkButton.setAttribute('aria-pressed', String(walkOn));
}
walkButton.addEventListener('click', () => {
  walkOn = !walkOn;
  showWalk();
  void window.aiko.call({ op: 'settings', walk: walkOn });
});
showWalk();

for (const button of document.querySelectorAll<HTMLButtonElement>('[data-new]')) {
  button.textContent = text(button.dataset.new === 'white' ? 'New game: I play white' : 'New game: I play black');
  button.addEventListener('click', () => {
    if (busy) return;
    clearMarks();
    selected = null;
    void window.aiko
      .call({ op: 'new', person_plays: button.dataset.new })
      .then((next) => {
        state = null;
        return apply(next as unknown as GameState);
      });
  });
}

resize();
frameLoop();
void refresh();
setInterval(() => void refresh(), POLL_MS);
