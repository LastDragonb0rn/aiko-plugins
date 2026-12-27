/**
 * Nardy: a wooden board with 24 points, white and dark checkers, two dice
 * on the bar. Seen from the person's side: their head at the near right,
 * their home at the far right. Tap one of your checkers, then a lit point
 * (or the tray, to bear off). The little players of each side stand at the
 * long edges; checkers slide along an arc and the dice tumble on each roll.
 * The table protocol, the lobby and a friend's companion are the shared
 * `official/_table` code.
 *
 * «2D / 3D» (roadmap 6.5.7): a phone held upright starts on the flat board,
 * upright, each point a full-width row a finger can hit; a tablet and a PC
 * start in 3D. The seat tags and the «who is winning» bar (pips to go) stand
 * under the hint in both, never on the board.
 */
import * as THREE from 'three';

import { Player } from '../../chess/page/player';
import { Sounds } from '../../chess/page/sounds';
import { everyFrame } from '../../chess/page/loop';
import { keep, recall } from '../../_table/store.ts';
import { TableClient, type Aiko } from '../../_table/client.ts';
import { figureFor } from '../../_table/figures.ts';
import { chosenView, drawLead, drawViewButton, switchView, type ViewMode } from '../../_table/view.ts';
import type { Seat, TableState } from '../../_table/seats.ts';
import { myTurn, seatName } from '../../_table/seats.ts';
import { flatChecker, flatPlace, flatRow, homeNews, movable, movesFrom, mySide, newMoves, rolledAgain, sideOf, slotOf, standingNumbers, type Move } from './logic.ts';
import { text } from './words.ts';

declare global {
  interface Window {
    aiko: Aiko;
  }
}

const aiko = window.aiko;
const sounds = new Sounds();
let soundOn = recall('aiko.nardy.sound') !== 'off';
let mode: ViewMode = chosenView('nardy', window.innerWidth, window.innerHeight);
document.body.dataset.view = mode;

// ---- board geometry ----------------------------------------------------------------------

const PT = 0.3; // a point's width
const BAR = 0.36; // the bar between the halves
const HALF_W = PT * 6;
const W = HALF_W * 2 + BAR;
const D = 3.0; // the board's depth
const POINT_LEN = 1.25;
const R = 0.13; // a checker's radius
const H = 0.06; // and height
const TRAY_X = W / 2 + 0.35;

/** The centre of a slot's base (at the edge) and the direction its stack grows (toward the middle). */
function slotBase(slot: number): { x: number; z: number; dir: number } {
  const near = slot < 12;
  const k = near ? slot : slot - 12;
  // Near row: slot 0 at the right; far row: slot 12 at the left.
  const i = near ? 11 - k : k;
  const x = -W / 2 + (i + 0.5) * PT + (i >= 6 ? BAR : 0);
  return { x, z: near ? D / 2 - 0.08 : -D / 2 + 0.08, dir: near ? -1 : 1 };
}

/** Where the n-th checker of a stack of `count` stands on a slot. */
function stackSpot(slot: number, n: number, count: number): THREE.Vector3 {
  const b = slotBase(slot);
  const step = count > 5 ? (POINT_LEN - R * 2) / (count - 1) : R * 2;
  return new THREE.Vector3(b.x, H / 2 + 0.02, b.z + b.dir * (R + n * Math.min(R * 2, step)));
}

// ---- scene ----------------------------------------------------------------------------

const canvas = document.querySelector<HTMLCanvasElement>('#board')!;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
scene.add(new THREE.HemisphereLight('#f6f0e6', '#1d1a17', 1.4));
const sun = new THREE.DirectionalLight('#ffffff', 1.5);
sun.position.set(2, 7, 3);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
scene.add(sun);

function boardTexture(): THREE.Texture {
  const c = document.createElement('canvas');
  const scale = 300;
  c.width = Math.round(W * scale);
  c.height = Math.round(D * scale);
  const g = c.getContext('2d')!;
  g.fillStyle = '#d9b98c';
  g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = '#7a4b2a';
  g.fillRect(HALF_W * scale, 0, BAR * scale, c.height);
  for (let slot = 0; slot < 24; slot++) {
    const b = slotBase(slot);
    const x = (b.x + W / 2) * scale;
    const z = (b.z + D / 2) * scale;
    g.fillStyle = slot % 2 ? '#3e2a1c' : '#a1452e';
    g.beginPath();
    g.moveTo(x - (PT / 2) * scale + 3, z);
    g.lineTo(x + (PT / 2) * scale - 3, z);
    g.lineTo(x, z + b.dir * POINT_LEN * scale);
    g.closePath();
    g.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

const frame3d = new THREE.Mesh(
  new THREE.BoxGeometry(W + 0.3, 0.14, D + 0.3),
  new THREE.MeshStandardMaterial({ color: '#5a3a24', roughness: 0.6 })
);
frame3d.position.y = -0.08;
frame3d.receiveShadow = true;
scene.add(frame3d);
const surface = new THREE.Mesh(new THREE.PlaneGeometry(W, D), new THREE.MeshStandardMaterial({ map: boardTexture(), roughness: 0.8 }));
surface.rotation.x = -Math.PI / 2;
surface.position.y = 0.001;
surface.receiveShadow = true;
scene.add(surface);
const tray = new THREE.Mesh(
  new THREE.BoxGeometry(0.42, 0.06, D * 0.8),
  new THREE.MeshStandardMaterial({ color: '#4a3020', roughness: 0.7 })
);
tray.position.set(TRAY_X, -0.04, 0);
scene.add(tray);

const checkers = new THREE.Group();
scene.add(checkers);
const marks = new THREE.Group();
scene.add(marks);
const checkerGeometry = new THREE.CylinderGeometry(R, R, H, 32);
const sideMaterial = [
  new THREE.MeshStandardMaterial({ color: '#f1ece2', roughness: 0.45 }),
  new THREE.MeshStandardMaterial({ color: '#2a2522', roughness: 0.45 }),
];
const pickedMaterial = new THREE.MeshStandardMaterial({ color: '#f2c94c', emissive: '#5a4300', roughness: 0.4 });
const markMaterial = new THREE.MeshBasicMaterial({ color: '#f2c94c', transparent: true, opacity: 0.45, depthWrite: false });

function resize(): void {
  const w = window.innerWidth;
  const h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  // Steep (about 65 degrees down, it was 53), as Battleship's (6.5.7): the far
  // points no longer shrink; the tags and the bar take the top, so the board sits lower.
  // Upright, the whole board and its tray fill the width.
  const upright = camera.aspect < 0.8;
  const distance = upright ? 7.8 / camera.aspect : camera.aspect < 1.2 ? 8 : 7.2;
  const x = upright ? 0.27 : 0;
  camera.position.set(x, distance * 0.9, distance * 0.42);
  camera.lookAt(x, 0, 0.05);
  placePanels();
  placeTable();
  if (client?.current && mode === 'flat') drawFlat(client.current, null);
}
window.addEventListener('resize', resize);

// ---- dice ------------------------------------------------------------------------------

function dieFace(n: number): THREE.Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!;
  g.fillStyle = '#fbf8f2';
  g.fillRect(0, 0, 128, 128);
  g.fillStyle = '#1d1b19';
  const at: Record<number, number[][]> = {
    1: [[64, 64]],
    2: [[36, 36], [92, 92]],
    3: [[32, 32], [64, 64], [96, 96]],
    4: [[36, 36], [92, 36], [36, 92], [92, 92]],
    5: [[34, 34], [94, 34], [64, 64], [34, 94], [94, 94]],
    6: [[38, 30], [90, 30], [38, 64], [90, 64], [38, 98], [90, 98]],
  };
  for (const [x, y] of at[n]) {
    g.beginPath();
    g.arc(x, y, 11, 0, Math.PI * 2);
    g.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
// Box faces in three's order: +x, -x, +y, -y, +z, -z; the top (+y) shows 1 before turning.
const FACES = [3, 4, 1, 6, 2, 5];
const dieMaterials = FACES.map((n) => new THREE.MeshStandardMaterial({ map: dieFace(n), roughness: 0.5 }));
const dice = [0, 1].map((i) => {
  const cube = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.2, 0.2), dieMaterials);
  cube.position.set(0, 0.1, (i - 0.5) * 0.4);
  cube.castShadow = true;
  scene.add(cube);
  return cube;
});
/** The turn that puts face `n` on top. */
const TOP: Record<number, THREE.Euler> = {
  1: new THREE.Euler(0, 0, 0),
  6: new THREE.Euler(Math.PI, 0, 0),
  3: new THREE.Euler(0, 0, Math.PI / 2),
  4: new THREE.Euler(0, 0, -Math.PI / 2),
  2: new THREE.Euler(-Math.PI / 2, 0, 0),
  5: new THREE.Euler(Math.PI / 2, 0, 0),
};
let tumble = 0;
const diceTarget = [new THREE.Quaternion(), new THREE.Quaternion()];

function showDice(rolled: number[] | undefined, used: number[], roll: boolean): void {
  if (!rolled) return;
  rolled.forEach((n, i) => {
    diceTarget[i].setFromEuler(TOP[n] ?? TOP[1]);
    // A die whose number is spent looks darker.
    const spent = !used.includes(n) || (rolled[0] === rolled[1] && used.length === 0);
    for (const m of dieMaterials) m.color.set('#ffffff');
    dice[i].scale.setScalar(spent && used.length < (rolled[0] === rolled[1] ? 4 : 2) ? 0.85 : 1);
  });
  if (roll) {
    tumble = 0.7;
    if (soundOn) sounds.play('bump', 0.5, 0.4);
  }
}

// ---- checkers -----------------------------------------------------------------------------

interface Slide {
  mesh: THREE.Mesh;
  from: THREE.Vector3;
  to: THREE.Vector3;
  t: number;
}
const slides: Slide[] = [];
let picked = -1;

function drawBoard(state: TableState, before: TableState | null): void {
  checkers.clear();
  marks.clear();
  const v = state.view;
  if (!v.board) return;
  const me = mySide(state);
  const counts = new Map<number, number>();
  (v.board as [number, number][]).forEach(([owner, count], point) => {
    if (owner < 0) return;
    const slot = slotOf(point, me);
    counts.set(slot, count);
    for (let n = 0; n < count; n++) {
      const mesh = new THREE.Mesh(checkerGeometry, point === picked && n === count - 1 ? pickedMaterial : sideMaterial[owner]);
      mesh.position.copy(stackSpot(slot, n, count));
      mesh.castShadow = true;
      mesh.userData = { point, top: n === count - 1 };
      checkers.add(mesh);
    }
  });
  // Checkers borne off lie in the tray, each side at its own end.
  (v.off as number[]).forEach((count, side) => {
    for (let n = 0; n < count; n++) {
      const mesh = new THREE.Mesh(new THREE.CylinderGeometry(R, R, H * 0.4, 24), sideMaterial[side]);
      mesh.rotation.x = Math.PI / 2;
      const mine = side === me;
      mesh.position.set(TRAY_X, 0.08, (mine ? -1 : 1) * (D * 0.38 - n * (H * 0.45)));
      checkers.add(mesh);
    }
  });
  // The checker that moved last slides in from where it was.
  const fresh = newMoves(before, state);
  if (fresh) {
    for (const move of fresh.moves) {
      if (move.to === 'off') continue;
      const slot = slotOf(move.to, me);
      const top = checkers.children.find((c) => c.userData.point === move.to && c.userData.top) as THREE.Mesh | undefined;
      if (!top) continue;
      const fromSlot = slotOf(move.at, me);
      const from = stackSpot(fromSlot, Math.max(0, (counts.get(fromSlot) ?? 0)), (counts.get(fromSlot) ?? 0) + 1);
      slides.push({ mesh: top, from, to: top.position.clone(), t: 0 });
      top.position.copy(from);
      void slot;
    }
    if (soundOn) sounds.play('slide', 0.5, 0.4);
    const mover = ((v.sides as string[][])[fresh.side] ?? [])[0];
    figures.get(mover)?.player.react('hop');
  }
  // The points the picked checker may go to.
  if (picked >= 0) {
    for (const m of movesFrom(state, picked)) {
      const mark = new THREE.Mesh(new THREE.PlaneGeometry(PT * 0.9, m.to === 'off' ? D * 0.8 : POINT_LEN), markMaterial);
      mark.rotation.x = -Math.PI / 2;
      if (m.to === 'off') mark.position.set(TRAY_X, 0.03, 0);
      else {
        const b = slotBase(slotOf(m.to, me));
        mark.position.set(b.x, 0.004, b.z + (b.dir * POINT_LEN) / 2);
      }
      mark.userData = { move: m };
      marks.add(mark);
    }
  }
}

// ---- little players -------------------------------------------------------------------

interface Figure {
  player: Player;
  at: THREE.Vector3;
}
const figures = new Map<string, Figure>();

function layoutFigures(state: TableState): void {
  const ids = new Set(state.seats.map((s) => s.id));
  for (const [id, figure] of figures) {
    if (!ids.has(id)) {
      scene.remove(figure.player.root);
      figures.delete(id);
    }
  }
  const me = mySide(state);
  const sides = (state.view.sides as string[][] | undefined) ?? [];
  state.seats.forEach((seat: Seat, k) => {
    let figure = figures.get(seat.id);
    if (!figure) {
      const player = figureFor(seat, aiko);
      player.root.scale.setScalar(0.7);
      scene.add(player.root);
      figure = { player, at: new THREE.Vector3() };
      figures.set(seat.id, figure);
    }
    const side = sides.findIndex((m) => m.includes(seat.id));
    const team = side >= 0 ? sides[side] : state.seats.map((s) => s.id);
    const n = Math.max(0, team.indexOf(seat.id));
    const spread = (n - (team.length - 1) / 2) * 0.6;
    if (side < 0) figure.at.set((k - (state.seats.length - 1) / 2) * 0.7, 0, D / 2 + 0.55);
    else if (side === me) figure.at.set(spread, 0, D / 2 + 0.55);
    else figure.at.set(spread, 0, -D / 2 - 0.55);
    figure.player.root.position.copy(figure.at);
    figure.player.root.lookAt(figure.at.x, 0, 0);
  });
}

// ---- seat tags and the «who is winning» bar, under the hint ---------------------------

const standingBox = document.querySelector<HTMLDivElement>('#standing')!;
const leadBar = document.querySelector<HTMLDivElement>('#lead')!;
const tagsMine = document.querySelector<HTMLDivElement>('#tags-mine')!;
const tagsTheirs = document.querySelector<HTMLDivElement>('#tags-theirs')!;

/** Each seat's tag (name, pips, off), your side left and theirs right, in a row under the hint: never on the board. */
function drawTags(state: TableState): void {
  const v = state.view;
  const me = mySide(state);
  tagsMine.innerHTML = '';
  tagsTheirs.innerHTML = '';
  const told = new Set<number>();
  for (const seat of state.seats) {
    const tag = document.createElement('div');
    tag.className = 'seat';
    const name = document.createElement('strong');
    name.textContent = seatName(seat, text) + (seat.id === state.me ? ` (${text('you')})` : '');
    tag.append(name);
    const side = sideOf(state, seat.id);
    // The numbers belong to the side: once is enough when two play on it.
    if (v.pips && side >= 0 && !told.has(side)) {
      told.add(side);
      const info = document.createElement('span');
      info.textContent = `${side === 0 ? '○' : '●'} ${text('Pips: {n}', { n: v.pips[side] })} · ${text('Off: {n}', { n: v.off[side] })}`;
      tag.append(info);
    }
    tag.classList.toggle('waiting', state.waiting.includes(seat.id));
    (side >= 0 && side !== me ? tagsTheirs : tagsMine).append(tag);
  }
}

/** The bar: pips to go on each side, the very numbers she is told; fewer is better, so the side ahead has the longer part. */
function drawStanding(state: TableState): void {
  const numbers = state.playing || state.view.winner >= 0 ? standingNumbers(state) : null;
  leadBar.hidden = !numbers;
  if (numbers) drawLead(leadBar, numbers.mine, numbers.theirs, text('Pips to go: yours {mine}, theirs {theirs} (fewer is better)', numbers), true);
  standingBox.hidden = !state.seats.length;
}

/** The bar and tags go just under the hint and the buttons; the flat board fills the rest. */
function placePanels(): void {
  const hud = document.querySelector('.hud')!.getBoundingClientRect();
  const tools = document.querySelector('.tools')!.getBoundingClientRect();
  standingBox.style.top = `${Math.max(hud.bottom, tools.bottom) + 8}px`;
  const top = standingBox.hidden ? Math.max(hud.bottom, tools.bottom) : standingBox.getBoundingClientRect().bottom;
  const bottom = document.querySelector('.bottom')!.getBoundingClientRect();
  flat.style.top = `${top + 12}px`;
  flat.style.bottom = `${window.innerHeight - (bottom.height > 0 ? bottom.top : window.innerHeight - 12) + 12}px`;
}

/** On a phone the table stands in the middle of the room left under the tags, not behind them (aisuka M449). */
function placeTable(): void {
  const w = window.innerWidth;
  const h = window.innerHeight;
  if (camera.aspect < 0.8) camera.setViewOffset(w, h, 0, -parseFloat(flat.style.top) / 2, w, h);
  else camera.clearViewOffset();
  camera.updateProjectionMatrix();
}

// ---- the flat view ------------------------------------------------------------------

const flat = document.querySelector<HTMLDivElement>('#flat')!;
/** The points the last moves landed on, marked once on the flat view. */
let freshPoints = new Set<number>();

/** The board upright, each point a row: tap your checker, then a lit point (or «Bear off»). */
function drawFlat(state: TableState, before: TableState | null): void {
  flat.innerHTML = '';
  const v = state.view;
  if (mode !== 'flat' || !v.board) return;
  placePanels();
  const rect = flat.getBoundingClientRect();
  const BAR_H = 36;
  const row = flatRow(rect.height - 12 - BAR_H);
  const width = Math.min(rect.width - 32, 520);
  const me = mySide(state);
  const fresh = newMoves(before, state);
  if (fresh) freshPoints = new Set(fresh.moves.filter((m) => m.to !== 'off').map((m) => m.to as number));
  const can = myTurn(state) ? movable(state) : new Set<number>();
  const targets = new Map<number, Move>();
  if (picked >= 0) for (const m of movesFrom(state, picked)) if (m.to !== 'off') targets.set(m.to as number, m);
  const board = document.createElement('div');
  board.className = 'nardy';
  board.style.width = `${width}px`;
  board.style.gridTemplateRows = `repeat(6, ${row}px) ${BAR_H}px repeat(6, ${row}px)`;
  // Two columns inside the 6 px padding, with 6 px between them.
  const { size: ck, lap } = flatChecker(row, (width - 18) / 2);
  board.style.setProperty('--lap', `${-lap}px`);
  (v.board as [number, number][]).forEach(([owner, count], point) => {
    const slot = slotOf(point, me);
    const place = flatPlace(slot);
    const node = document.createElement('button');
    node.type = 'button';
    node.className = `pt ${place.column}${slot % 2 ? ' alt' : ''}`;
    node.dataset.noRipple = '';
    node.dataset.point = String(point);
    node.style.gridColumn = place.column === 'left' ? '1' : '2';
    node.style.gridRow = String(place.row < 6 ? place.row + 1 : place.row + 2);
    node.setAttribute('aria-label', text('Point {n}', { n: point + 1 }));
    const num = document.createElement('span');
    num.className = 'num';
    num.textContent = String(point + 1);
    node.append(num);
    if (owner >= 0) {
      const shown = Math.min(count, 5);
      for (let n = 0; n < shown; n++) {
        const c = document.createElement('i');
        c.className = `ck s${owner}`;
        c.style.width = c.style.height = `${ck}px`;
        node.append(c);
      }
      if (count > 5) {
        const n = document.createElement('span');
        n.className = 'n';
        n.textContent = String(count);
        node.append(n);
      }
    }
    if (point === picked) node.classList.add('picked');
    else if (picked < 0 && can.has(point)) node.classList.add('can');
    if (targets.has(point)) node.classList.add('to');
    if (freshPoints.has(point)) node.classList.add('fresh');
    node.disabled = !(can.has(point) || targets.has(point));
    node.addEventListener('click', () => {
      sounds.unlock();
      tapPoint(point);
    });
    board.append(node);
  });
  const bar = document.createElement('div');
  bar.className = 'bar';
  bar.style.gridRow = '7';
  const rolled = v.rolled as number[] | undefined;
  if (rolled) {
    const left = [...((v.dice ?? []) as number[])];
    rolled.forEach((n) => {
      const die = document.createElement('span');
      die.className = 'die';
      die.textContent = String(n);
      const at = left.indexOf(n);
      if (at >= 0) left.splice(at, 1);
      else die.classList.add('spent');
      bar.append(die);
    });
  }
  board.append(bar);
  flat.append(board);
}

/** A tap on a point, on the flat view: pick your checker, move to a lit point, or drop the pick. */
function tapPoint(point: number): void {
  const state = client.current;
  if (!state || !myTurn(state)) return;
  if (picked >= 0) {
    const move = movesFrom(state, picked).find((m) => m.to === point);
    if (move) {
      picked = -1;
      void client.send({ op: 'act', seat: state.me, action: 'move', at: move.at, die: move.die });
      return;
    }
  }
  picked = movable(state).has(point) ? (picked === point ? -1 : point) : -1;
  if (picked >= 0 && soundOn) sounds.play('lift', 0.4, 0.3);
  drawBoard(state, state);
  drawActions(state);
  drawFlat(state, state);
}

// ---- buttons and the status line ------------------------------------------------------

const actions = document.querySelector<HTMLDivElement>('#actions')!;
const status = document.querySelector<HTMLSpanElement>('#status')!;
const soundButton = document.querySelector<HTMLButtonElement>('[data-sound]')!;

function showSound(): void {
  soundButton.textContent = text(soundOn ? 'Sound: on' : 'Sound: off');
  soundButton.setAttribute('aria-pressed', String(soundOn));
}
soundButton.addEventListener('click', () => {
  soundOn = !soundOn;
  keep('aiko.nardy.sound', soundOn ? 'on' : 'off');
  sounds.unlock();
  showSound();
});
showSound();

function drawActions(state: TableState): void {
  actions.innerHTML = '';
  // The flat view has no tray to tap: a big «Bear off» when the picked checker may leave.
  const off = mode === 'flat' && picked >= 0 && myTurn(state) ? movesFrom(state, picked).find((m) => m.to === 'off') : undefined;
  if (off) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'off';
    b.textContent = text('Bear off');
    b.addEventListener('click', () => {
      picked = -1;
      void client.send({ op: 'act', seat: state.me, action: 'move', at: off.at, die: off.die });
    });
    actions.append(b);
  }
  if (myTurn(state) && state.legal[state.me]?.pass) {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = text('Pass');
    b.addEventListener('click', () => void client.send({ op: 'act', seat: state.me, action: 'pass' }));
    actions.append(b);
  }
}

function statusLine(state: TableState): string {
  const v = state.view;
  const names = Object.fromEntries(state.seats.map((s) => [s.id, seatName(s, text)]));
  if (v.winner !== undefined && v.winner >= 0) {
    return text(v.winner === mySide(state) ? 'Your side won' : 'Your side lost') + (v.mars ? ` · ${text('Mars!')}` : '');
  }
  if (!state.playing) return text('Waiting for players');
  const dice = v.rolled ? `${v.rolled[0]}:${v.rolled[1]} · ` : '';
  if (myTurn(state)) {
    return dice + text(state.legal[state.me]?.pass ? 'No move is possible' : 'Your move: tap a checker, then where it goes');
  }
  return dice + text('{name} is thinking…', { name: state.waiting.map((s) => names[s]).join(', ') });
}

function show(state: TableState, before: TableState | null): void {
  if (!myTurn(state) || !movable(state).has(picked)) picked = -1;
  layoutFigures(state);
  drawBoard(state, before);
  drawTags(state);
  drawStanding(state);
  drawActions(state);
  showDice(state.view.rolled, state.view.dice ?? [], rolledAgain(before, state) && !!before);
  status.textContent = statusLine(state);
  drawFlat(state, before);
  const v = state.view;
  if (v.winner !== undefined && v.winner >= 0 && !(before && before.view.winner >= 0)) {
    for (const [id, figure] of figures) figure.player.react(sideOf(state, id) === v.winner ? 'cheer' : 'sad');
    if (soundOn) sounds.play(v.winner === mySide(state) ? 'win' : 'lose', 0.7, 1);
  }
}

const client = new TableClient(aiko, { key: 'nardy', text, show, news: homeNews });

// ---- «2D / 3D» ------------------------------------------------------------------------

const viewButton = document.querySelector<HTMLButtonElement>('#view')!;
drawViewButton(viewButton, mode, text);
viewButton.addEventListener('click', () => {
  sounds.unlock();
  mode = switchView('nardy', mode);
  document.body.dataset.view = mode;
  drawViewButton(viewButton, mode, text);
  if (client.current) show(client.current, client.current);
});

// ---- taps ---------------------------------------------------------------------------------

const ray = new THREE.Raycaster();
const pointer = new THREE.Vector2();

canvas.addEventListener('pointerup', (event) => {
  const state = client.current;
  if (mode !== '3d' || !state || !myTurn(state)) return;
  sounds.unlock();
  const rect = canvas.getBoundingClientRect();
  pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
  ray.setFromCamera(pointer, camera);
  // A lit destination first, then a checker of one's own.
  const mark = ray.intersectObjects(marks.children)[0];
  if (mark) {
    const move = mark.object.userData.move as Move;
    picked = -1;
    void client.send({ op: 'act', seat: state.me, action: 'move', at: move.at, die: move.die });
    return;
  }
  const hit = ray.intersectObjects(checkers.children)[0] ?? ray.intersectObject(surface)[0];
  let point: number | undefined = hit?.object.userData.point;
  if (point === undefined && hit) {
    // A tap on a point's triangle, not on a checker.
    const me = mySide(state);
    for (let p = 0; p < 24; p++) {
      const b = slotBase(slotOf(p, me));
      if (Math.abs(hit.point.x - b.x) < PT / 2 && Math.abs(hit.point.z - (b.z + (b.dir * POINT_LEN) / 2)) < POINT_LEN / 2) point = p;
    }
  }
  picked = point !== undefined && movable(state).has(point) ? (picked === point ? -1 : point) : -1;
  if (picked >= 0 && soundOn) sounds.play('lift', 0.4, 0.3);
  drawBoard(state, state);
});

// ---- the loop -------------------------------------------------------------------------

const clock = new THREE.Clock();
const SLIDE_S = 0.45;

function loop(): void {
  const dt = Math.min(0.05, clock.getDelta());
  for (let i = slides.length - 1; i >= 0; i--) {
    const s = slides[i];
    s.t += dt / SLIDE_S;
    const k = Math.min(1, s.t);
    const ease = 1 - Math.pow(1 - k, 3);
    s.mesh.position.lerpVectors(s.from, s.to, ease);
    s.mesh.position.y += Math.sin(k * Math.PI) * 0.35;
    if (k >= 1) slides.splice(i, 1);
  }
  if (tumble > 0) {
    tumble -= dt;
    dice.forEach((d, i) => {
      d.rotation.x += dt * (14 + i * 3);
      d.rotation.z += dt * (11 - i * 2);
      d.position.y = 0.1 + Math.abs(Math.sin(tumble * 12)) * 0.15;
    });
  } else {
    dice.forEach((d, i) => {
      d.quaternion.slerp(diceTarget[i], Math.min(1, dt * 12));
      d.position.y = 0.1;
    });
  }
  // The flat view draws nothing here: the 3D table rests until it is shown again.
  if (mode !== '3d') return;
  for (const figure of figures.values()) figure.player.update(dt, 0, 0, 0);
  renderer.render(scene, camera);
}

document.title = text('Nardy');
document.querySelector('#boot')?.remove();
resize();
/** The hint, the tags or the buttons grew after the board was drawn: it is drawn again for the room left (M446, M449). */
function refit(): void {
  placePanels();
  placeTable();
  if (client.current && mode === 'flat') drawFlat(client.current, null);
}
if (typeof ResizeObserver !== 'undefined') {
  const watch = new ResizeObserver(refit);
  for (const panel of ['.hud', '#standing', '.bottom']) watch.observe(document.querySelector(panel)!);
}
// One frame that throws must not stop the table (aisuka M198).
everyFrame(loop);
client.run();
