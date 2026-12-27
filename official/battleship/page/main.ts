/**
 * Battleship: two seas on a table, your side's on the left with your ships,
 * the other side's on the right where you fire. The little players of each
 * side stand behind their sea; a shot flies from the shooter to the cell and
 * lands with a splash or a burst of fire. The table protocol, the lobby and
 * a friend's companion are the shared `official/_table` code.
 *
 * «2D / 3D» (roadmap 6.5.7): a phone held upright starts on the flat view,
 * both seas from above with big cells, where a tap aims and «Fire» shoots;
 * a tablet and a PC start in 3D. The seat tags and the «who is winning» bar
 * stand under the hint in both, never on a sea.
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
import {
  GUTTER,
  SHORT,
  SIZE,
  aimAt,
  battleOn,
  canFire,
  cellAt,
  cellMarks,
  cellName,
  fireMove,
  flatLayout,
  homeNews,
  key,
  letters,
  mySide,
  newShot,
  nudge,
  sideOf,
  standingNumbers,
} from './logic.ts';
import { text } from './words.ts';

declare global {
  interface Window {
    aiko: Aiko;
  }
}

const aiko = window.aiko;
const lang = aiko.lang === 'uk' || aiko.lang === 'ru' ? aiko.lang : 'en';
const TILE = 0.2;
const SEA = SIZE * TILE;
const GAP = 0.55;
const sounds = new Sounds();
let soundOn = recall('aiko.battleship.sound') !== 'off';
let mode: ViewMode = chosenView('battleship', window.innerWidth, window.innerHeight);
document.body.dataset.view = mode;

// ---- scene --------------------------------------------------------------------------

const canvas = document.querySelector<HTMLCanvasElement>('#sea')!;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
scene.add(new THREE.HemisphereLight('#eef3f8', '#1a1c22', 1.4));
const sun = new THREE.DirectionalLight('#ffffff', 1.5);
sun.position.set(2, 7, 4);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
scene.add(sun);

// A phone held upright gets the seas one behind the other, the other side's further away.
let stacked = window.innerWidth / window.innerHeight < 0.8;
const table = new THREE.Mesh(
  new THREE.BoxGeometry(1, 0.12, 1),
  new THREE.MeshStandardMaterial({ color: '#5a3a24', roughness: 0.7 })
);
table.position.y = -0.07;
table.receiveShadow = true;
scene.add(table);

/** Each sea's centre: `left` is the viewer's own (nearer when stacked). */
const seaCentre = (left: boolean) =>
  stacked
    ? new THREE.Vector3(0, 0, (left ? 1 : -1) * (SEA / 2 + GAP / 2 + 0.2))
    : new THREE.Vector3((left ? -1 : 1) * (SEA / 2 + GAP / 2), 0, 0);

function seaTexture(): THREE.Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 640;
  const g = c.getContext('2d')!;
  g.fillStyle = '#1d4f72';
  g.fillRect(0, 0, 640, 640);
  g.strokeStyle = 'rgba(255,255,255,0.28)';
  g.lineWidth = 2;
  for (let i = 0; i <= SIZE; i++) {
    g.beginPath();
    g.moveTo(i * 64, 0);
    g.lineTo(i * 64, 640);
    g.moveTo(0, i * 64);
    g.lineTo(640, i * 64);
    g.stroke();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

function marksTexture(): THREE.Texture {
  // Column letters along the far edge and row numbers along the left edge.
  const c = document.createElement('canvas');
  c.width = c.height = 768;
  const g = c.getContext('2d')!;
  g.fillStyle = 'rgba(255,255,255,0.85)';
  g.font = '600 40px system-ui, sans-serif';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  // The sea fills the last 640 px each way; the 128 px margin holds the marks.
  const step = 640 / SIZE;
  for (let i = 0; i < SIZE; i++) {
    g.fillText(letters(lang)[i], 128 + i * step + step / 2, 92);
    g.fillText(String(i + 1), 88, 128 + i * step + step / 2);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const waterMaterial = new THREE.MeshStandardMaterial({ map: seaTexture(), roughness: 0.35, metalness: 0.05 });
const marksMaterial = new THREE.MeshBasicMaterial({ map: marksTexture(), transparent: true, depthWrite: false });
const seas: THREE.Mesh[] = [];
const marks: THREE.Mesh[] = [];
for (let i = 0; i < 2; i++) {
  const water = new THREE.Mesh(new THREE.PlaneGeometry(SEA, SEA), waterMaterial);
  water.rotation.x = -Math.PI / 2;
  water.receiveShadow = true;
  scene.add(water);
  seas.push(water);
  // The marks plane reaches one fifth of a sea further left and further away.
  const mark = new THREE.Mesh(new THREE.PlaneGeometry(SEA * 1.2, SEA * 1.2), marksMaterial);
  mark.rotation.x = -Math.PI / 2;
  scene.add(mark);
  marks.push(mark);
}

function placeSeas(): void {
  [true, false].forEach((left, i) => {
    seas[i].position.copy(seaCentre(left)).setY(0.005);
    marks[i].position.copy(seaCentre(left)).add(new THREE.Vector3(-SEA * 0.1, 0.006, -SEA * 0.1));
  });
  if (stacked) table.scale.set(SEA + 1.2, 1, SEA * 2 + GAP + 2.2);
  else table.scale.set(SEA * 2 + GAP + 0.9, 1, SEA + 1.4);
}
placeSeas();

const pieces = new THREE.Group();
scene.add(pieces);
const hover = new THREE.Mesh(
  new THREE.PlaneGeometry(TILE * 0.94, TILE * 0.94),
  new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.25, depthWrite: false })
);
hover.rotation.x = -Math.PI / 2;
hover.visible = false;
scene.add(hover);

function resize(): void {
  const w = window.innerWidth;
  const h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  const wasStacked = stacked;
  stacked = camera.aspect < 0.8;
  if (stacked !== wasStacked) placeSeas();
  if (stacked !== wasStacked || mode === 'flat') redraw();
  // Seas one behind the other need the camera higher; a squarish screen, further back.
  // A tall phone needs it further still, or the row numbers fall off the sides (M179).
  // Steep (about 65 degrees down, it was 52): the far sea's cells no longer shrink to slivers (6.5.7).
  // The tags and the bar take the top of the screen: the table sits a little lower.
  const distance = stacked ? Math.max(9.2, 9.2 * (0.52 / camera.aspect)) : camera.aspect < 1.2 ? 7.4 : 6;
  camera.position.set(0, distance * 0.9, distance * 0.42);
  camera.lookAt(0, 0, stacked ? -0.55 : -0.25);
  camera.updateProjectionMatrix();
  placePanels();
}
window.addEventListener('resize', resize);

/** A cell's centre on a sea. */
function cellSpot(left: boolean, cell: number[], y = 0): THREE.Vector3 {
  const c = seaCentre(left);
  return new THREE.Vector3(c.x - SEA / 2 + (cell[1] + 0.5) * TILE, y, c.z - SEA / 2 + (cell[0] + 0.5) * TILE);
}

const shipMaterial = new THREE.MeshStandardMaterial({ color: '#9aa3ad', roughness: 0.5, metalness: 0.3 });
const wreckMaterial = new THREE.MeshStandardMaterial({ color: '#3b3f45', roughness: 0.8 });
const hitMaterial = new THREE.MeshStandardMaterial({ color: '#e0502d', emissive: '#7a1d08', roughness: 0.5 });
const missMaterial = new THREE.MeshStandardMaterial({ color: '#f2f4f6', roughness: 0.6 });
const dotMaterial = new THREE.MeshBasicMaterial({ color: '#9fb6c8' });

function ship(left: boolean, cells: number[][], sunk: boolean): void {
  const rows = cells.map((c) => c[0]);
  const cols = cells.map((c) => c[1]);
  const across = new Set(rows).size === 1;
  const a = cellSpot(left, [Math.min(...rows), Math.min(...cols)]);
  const b = cellSpot(left, [Math.max(...rows), Math.max(...cols)]);
  const length = cells.length * TILE - 0.04;
  const hull = new THREE.Mesh(
    new THREE.BoxGeometry(across ? length : TILE * 0.7, 0.08, across ? TILE * 0.7 : length),
    sunk ? wreckMaterial : shipMaterial
  );
  hull.position.copy(a).lerp(b, 0.5).setY(sunk ? 0.02 : 0.05);
  hull.castShadow = true;
  pieces.add(hull);
  if (!sunk) {
    const deck = new THREE.Mesh(new THREE.BoxGeometry(across ? TILE * 0.5 : TILE * 0.36, 0.06, across ? TILE * 0.36 : TILE * 0.5), shipMaterial);
    deck.position.copy(hull.position).setY(0.12);
    pieces.add(deck);
  }
}

function peg(left: boolean, cell: number[], kind: 'hit' | 'miss' | 'dot'): void {
  const mesh =
    kind === 'dot'
      ? new THREE.Mesh(new THREE.CircleGeometry(0.018, 10), dotMaterial)
      : new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, kind === 'hit' ? 0.16 : 0.08, 12), kind === 'hit' ? hitMaterial : missMaterial);
  if (kind === 'dot') mesh.rotation.x = -Math.PI / 2;
  mesh.position.copy(cellSpot(left, cell, kind === 'dot' ? 0.012 : kind === 'hit' ? 0.12 : 0.05));
  mesh.castShadow = kind !== 'dot';
  pieces.add(mesh);
}

function drawSeas(state: TableState): void {
  pieces.clear();
  const v = state.view;
  if (!v.seas) return;
  const mine = mySide(state);
  for (const i of [0, 1]) {
    const left = i === mine;
    const sea = v.seas[i] as Record<string, any>;
    for (const s of (sea.ships ?? []) as number[][][]) {
      const sunk = s.every((c) => (sea.hits as number[][]).some((h) => h[0] === c[0] && h[1] === c[1]));
      ship(left, s, sunk);
    }
    if (!sea.ships) for (const s of (sea.sunk ?? []) as number[][][]) ship(left, s, true);
    for (const c of sea.hits as number[][]) peg(left, c, 'hit');
    for (const c of sea.misses as number[][]) peg(left, c, 'miss');
    for (const c of sea.cleared as number[][]) peg(left, c, 'dot');
  }
}

// ---- shots --------------------------------------------------------------------------

interface Flight {
  ball: THREE.Mesh;
  from: THREE.Vector3;
  to: THREE.Vector3;
  t: number;
  result: string;
  left: boolean;
}
const flights: Flight[] = [];
const bursts: { mesh: THREE.Mesh; t: number; v: THREE.Vector3 }[] = [];
const FLY_S = 0.7;

function fly(state: TableState, shot: Record<string, any>): void {
  const targetLeft = shot.side !== mySide(state);
  const figure = figures.get(shot.seat as string);
  const from = figure ? figure.at.clone().setY(0.6) : seaCentre(!targetLeft).setY(0.6);
  const ball = new THREE.Mesh(new THREE.SphereGeometry(0.045, 12, 8), new THREE.MeshStandardMaterial({ color: '#2b2d31', roughness: 0.4 }));
  ball.position.copy(from);
  scene.add(ball);
  flights.push({ ball, from, to: cellSpot(targetLeft, shot.cell, 0.05), t: 0, result: shot.result, left: targetLeft });
  figure?.player.react('hop');
}

function burst(at: THREE.Vector3, result: string): void {
  const fire = result !== 'miss';
  for (let i = 0; i < (fire ? 18 : 12); i++) {
    const mesh = new THREE.Mesh(
      new THREE.SphereGeometry(fire ? 0.025 : 0.02, 6, 4),
      new THREE.MeshBasicMaterial({ color: fire ? (i % 2 ? '#ffb03a' : '#ff5a24') : '#e8f4ff', transparent: true })
    );
    mesh.position.copy(at);
    const a = Math.random() * Math.PI * 2;
    const v = new THREE.Vector3(Math.cos(a) * 0.5, 1.2 + Math.random() * 0.8, Math.sin(a) * 0.5);
    scene.add(mesh);
    bursts.push({ mesh, t: 0, v });
  }
  if (soundOn) sounds.play(fire ? (result === 'sunk' ? 'shatter' : 'bump') : 'slide', fire ? 0.8 : 0.5, 0.6);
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
  const mine = mySide(state);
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
    // Before a battle everyone stands along the near edge; then each side behind its sea.
    const side = sides.findIndex((m) => m.includes(seat.id));
    const team = side >= 0 ? sides[side] : state.seats.map((s) => s.id);
    const n = team.indexOf(seat.id) >= 0 ? team.indexOf(seat.id) : k;
    const spread = (n - (team.length - 1) / 2) * 0.55;
    const near = seaCentre(true);
    const far = seaCentre(false);
    if (side < 0) figure.at.set((k - (state.seats.length - 1) / 2) * 0.7, 0, near.z + SEA / 2 + 0.45);
    else if (side === mine) figure.at.set(near.x + spread, 0, near.z + SEA / 2 + 0.45);
    else figure.at.set(far.x + spread, 0, far.z - SEA / 2 - 0.45);
    figure.player.root.position.copy(figure.at);
    figure.player.root.lookAt(figure.at.x, 0, 0);
  });
}

// ---- seat tags and the «who is winning» bar, under the hint ---------------------------

const standingBox = document.querySelector<HTMLDivElement>('#standing')!;
const leadBar = document.querySelector<HTMLDivElement>('#lead')!;
const tagsMine = document.querySelector<HTMLDivElement>('#tags-mine')!;
const tagsTheirs = document.querySelector<HTMLDivElement>('#tags-theirs')!;

/**
 * Each seat's tag (name, ships left), your side on the left and theirs on the
 * right, in a row under the hint: never on a sea, where a floating label hid
 * cells to fire at (aisuka M179, N5, N8, M237).
 */
function drawTags(state: TableState): void {
  const v = state.view;
  const mine = mySide(state);
  tagsMine.innerHTML = '';
  tagsTheirs.innerHTML = '';
  for (const seat of state.seats) {
    const tag = document.createElement('div');
    tag.className = 'seat';
    const name = document.createElement('strong');
    name.textContent = seatName(seat, text) + (seat.id === state.me ? ` (${text('you')})` : '');
    tag.append(name);
    const side = sideOf(state, seat.id);
    if (v.seas && side >= 0) {
      const info = document.createElement('span');
      info.textContent = text('Ships left: {n}', { n: v.seas[side].left });
      tag.append(info);
    }
    tag.classList.toggle('waiting', state.waiting.includes(seat.id));
    (side >= 0 && side !== mine ? tagsTheirs : tagsMine).append(tag);
  }
}

/** The bar: decks not hit on each side, the very numbers she is told (`view.standing`). */
function drawStanding(state: TableState): void {
  const numbers = state.playing || state.view.winner >= 0 ? standingNumbers(state) : null;
  leadBar.hidden = !numbers || !battleOn(state);
  if (numbers && !leadBar.hidden) {
    drawLead(leadBar, numbers.mine, numbers.theirs, text('Decks left: yours {mine}, theirs {theirs}', numbers));
  }
  standingBox.hidden = !state.seats.length;
}

/** The bar and tags go just under the hint and the buttons; the flat seas fill the rest. */
function placePanels(): void {
  const hud = document.querySelector('.hud')!.getBoundingClientRect();
  const tools = document.querySelector('.tools')!.getBoundingClientRect();
  standingBox.style.top = `${Math.max(hud.bottom, tools.bottom) + 8}px`;
  const top = standingBox.hidden ? Math.max(hud.bottom, tools.bottom) : standingBox.getBoundingClientRect().bottom;
  const bottom = document.querySelector('.bottom')!.getBoundingClientRect();
  flat.style.top = `${top + 10}px`;
  flat.style.bottom = `${window.innerHeight - (bottom.height > 0 ? bottom.top : window.innerHeight - 12) + 10}px`;
}

// ---- buttons and the status line ------------------------------------------------------

const actions = document.querySelector<HTMLDivElement>('#actions')!;
const status = document.querySelector<HTMLSpanElement>('#status')!;
const soundButton = document.querySelector<HTMLButtonElement>('[data-sound]')!;
let lastWord = '';

function showSound(): void {
  soundButton.textContent = text(soundOn ? 'Sound: on' : 'Sound: off');
  soundButton.setAttribute('aria-pressed', String(soundOn));
}
soundButton.addEventListener('click', () => {
  soundOn = !soundOn;
  keep('aiko.battleship.sound', soundOn ? 'on' : 'off');
  sounds.unlock();
  showSound();
});
showSound();

function button(label: string, onClick: () => void, place = ''): HTMLButtonElement {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = label;
  if (place) b.dataset.aiko = place;
  b.addEventListener('click', () => {
    sounds.unlock();
    onClick();
  });
  return b;
}

function drawActions(state: TableState): void {
  actions.innerHTML = '';
  const legal = state.legal[state.me] ?? {};
  if (myTurn(state) && legal.shuffle) {
    actions.append(
      button(text('Shuffle the ships'), () => void client.send({ op: 'act', seat: state.me, action: 'shuffle' }), 'shuffle'),
      button(text('Ready'), () => void client.send({ op: 'act', seat: state.me, action: 'ready' }))
    );
  } else if (mode === 'flat' && state.playing && battleOn(state) && !(state.view.winner >= 0)) {
    actions.append(fireRow(state));
  }
}

/** «Fire» and four 48 px nudges for the aim: the cells of a phone are smaller than a finger. */
function fireRow(state: TableState): HTMLDivElement {
  const row = document.createElement('div');
  row.className = 'fire-row';
  const ready = !!fireMove(state, aim);
  const nudger = (label: string, word: string, dr: number, dc: number) => {
    const b = button(label, () => {
      if (!aim || !client.current) return;
      aim = nudge(client.current, aim, dr, dc);
      redraw();
    });
    b.setAttribute('aria-label', text(word));
    b.title = text(word);
    b.disabled = !ready;
    return b;
  };
  const fire = button(aim && ready ? text('Fire at {cell}', { cell: cellName(aim, lang) }) : text('Fire'), () => {
    const move = fireMove(client.current, aim);
    if (!move) return;
    aim = null;
    void client.send(move);
  }, 'fire');
  fire.className = 'fire';
  fire.disabled = !ready;
  row.append(nudger('←', 'Aim left', 0, -1), nudger('↑', 'Aim up', -1, 0), fire, nudger('↓', 'Aim down', 1, 0), nudger('→', 'Aim right', 0, 1));
  return row;
}

// ---- the flat view ------------------------------------------------------------------

const flat = document.querySelector<HTMLDivElement>('#flat')!;
/** The cell the person aimed at on the flat view, fired by «Fire». */
let aim: [number, number] | null = null;
let fresh = '';

function board(state: TableState, side: number, size: number, theirs: boolean, map = false): HTMLDivElement {
  const sea = state.view.seas[side] as Record<string, any>;
  const marks = cellMarks(sea);
  const el = document.createElement('div');
  el.className = map ? 'board map' : 'board';
  el.style.gridTemplateColumns = `${map ? '' : `${GUTTER}px `}repeat(${SIZE}, ${size}px)`;
  el.style.gridTemplateRows = `auto ${map ? '' : `${GUTTER}px `}repeat(${SIZE}, ${size}px)`;
  el.dataset.sea = theirs ? 'theirs' : 'mine';
  const title = document.createElement('h2');
  title.textContent = text(theirs ? 'Their sea' : 'Your sea');
  el.append(title);
  const corner = document.createElement('span');
  corner.className = 'corner';
  corner.style.height = `${GUTTER}px`;
  el.append(corner);
  for (let c = 0; c < SIZE; c++) {
    const mark = document.createElement('span');
    mark.className = 'mark';
    mark.style.height = `${GUTTER}px`;
    mark.textContent = letters(lang)[c];
    el.append(mark);
  }
  const shooting = theirs && !!myTurn(state) && !!state.legal[state.me]?.fire;
  for (let r = 0; r < SIZE; r++) {
    const number = document.createElement('span');
    number.className = 'mark';
    number.textContent = String(r + 1);
    el.append(number);
    for (let c = 0; c < SIZE; c++) {
      const cell: [number, number] = [r, c];
      const kind = marks.get(key(cell));
      const node = document.createElement(theirs ? 'button' : 'span');
      node.className = 'cell';
      if (kind) node.classList.add(kind);
      if (aim && theirs && aim[0] === r && aim[1] === c) node.classList.add('aim');
      if (fresh === `${side}:${key(cell)}`) node.classList.add('fresh');
      if (node instanceof HTMLButtonElement) {
        node.type = 'button';
        node.dataset.noRipple = '';
        node.setAttribute('aria-label', cellName(cell, lang));
        node.disabled = !shooting || !canFire(state, cell);
        node.addEventListener('click', () => {
          sounds.unlock();
          aim = aimAt(client.current, cell);
          redraw();
        });
      }
      el.append(node);
    }
  }
  return el;
}

function drawFlat(state: TableState): void {
  flat.innerHTML = '';
  if (mode !== 'flat' || !state.view.seas) return;
  placePanels();
  const rect = flat.getBoundingClientRect();
  const { stacked: upright, cell, small, map } = flatLayout(
    rect.width - 12,
    rect.height,
    22,
    window.innerWidth < window.innerHeight,
    window.innerHeight < SHORT
  );
  flat.classList.toggle('stacked', upright);
  const mine = mySide(state);
  // Their sea first (on top when upright): that is where the person fires.
  flat.append(board(state, 1 - mine, cell, true), board(state, mine, small, false, map));
  fresh = '';
}

function statusLine(state: TableState): string {
  const v = state.view;
  const names = Object.fromEntries(state.seats.map((s) => [s.id, seatName(s, text)]));
  const waiting = state.waiting.map((s) => names[s]).filter(Boolean).join(', ');
  if (v.winner !== undefined && v.winner >= 0) return text(v.winner === mySide(state) ? 'Your side won' : 'Your side lost');
  if (!state.playing) return text('Waiting for players');
  const word = lastWord ? `${lastWord} · ` : '';
  if (!(v.ready as boolean[]).every(Boolean)) {
    return myTurn(state) ? text('Place your ships: shuffle until you like them, then Ready') : text('{name} is placing the ships…', { name: waiting });
  }
  if (myTurn(state)) return word + text(mode === 'flat' ? 'Your shot: tap a cell on their sea, then Fire' : 'Your shot: tap a cell on their sea');
  return word + text('{name} is aiming…', { name: waiting });
}

function show(state: TableState, before: TableState | null): void {
  layoutFigures(state);
  const shot = newShot(before, state);
  if (shot && before) {
    lastWord = `${cellName(shot.cell, lang)}: ${text(shot.result === 'miss' ? 'Miss' : shot.result === 'sunk' ? 'Sunk!' : 'Hit!')}`;
    if (mode === '3d') fly(state, shot);
    else {
      // No flight on the flat view: the cell flashes and the sound plays at once.
      fresh = `${1 - (shot.side as number)}:${key(shot.cell)}`;
      if (soundOn) sounds.play(shot.result === 'miss' ? 'slide' : shot.result === 'sunk' ? 'shatter' : 'bump', shot.result === 'miss' ? 0.5 : 0.8, 0.6);
    }
  }
  if (!state.playing) lastWord = '';
  aim = aimAt(state, aim);
  drawSeas(state);
  drawTags(state);
  drawStanding(state);
  drawActions(state);
  status.textContent = statusLine(state);
  drawFlat(state);
  const v = state.view;
  if (v.winner !== undefined && v.winner >= 0 && !(before && before.view.winner >= 0)) {
    for (const [id, figure] of figures) figure.player.react(sideOf(state, id) === v.winner ? 'cheer' : 'sad');
    if (soundOn) sounds.play(v.winner === mySide(state) ? 'win' : 'lose', 0.7, 1);
  }
}

const client = new TableClient(aiko, { key: 'battleship', text, show, news: homeNews });

// ---- «2D / 3D» ------------------------------------------------------------------------

const viewButton = document.querySelector<HTMLButtonElement>('#view')!;
drawViewButton(viewButton, mode, text);
viewButton.addEventListener('click', () => {
  sounds.unlock();
  mode = switchView('battleship', mode);
  document.body.dataset.view = mode;
  drawViewButton(viewButton, mode, text);
  aim = null;
  redraw();
});

/** Draw the last state again, after the seas moved (only ever called after load). */
function redraw(): void {
  if (client.current) show(client.current, client.current);
}

// ---- tapping the other sea ------------------------------------------------------------

const ray = new THREE.Raycaster();
const pointer = new THREE.Vector2();

function cellUnder(event: PointerEvent): [number, number] | null {
  const state = client.current;
  if (mode !== '3d' || !state || !myTurn(state) || !state.legal[state.me]?.fire) return null;
  const rect = canvas.getBoundingClientRect();
  pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
  ray.setFromCamera(pointer, camera);
  const hit = ray.intersectObject(seas[1])[0];
  if (!hit) return null;
  const c = seaCentre(false);
  const cell = cellAt(hit.point.x - c.x, hit.point.z - c.z, TILE);
  return cell && canFire(state, cell) ? cell : null;
}

canvas.addEventListener('pointermove', (event) => {
  const cell = cellUnder(event);
  hover.visible = !!cell;
  if (cell) hover.position.copy(cellSpot(false, cell, 0.01));
});
canvas.addEventListener('pointerup', (event) => {
  const cell = cellUnder(event);
  if (!cell || !client.current) return;
  sounds.unlock();
  hover.visible = false;
  void client.send({ op: 'act', seat: client.current.me, action: 'fire', cell });
});

// ---- the loop -------------------------------------------------------------------------

const clock = new THREE.Clock();
function frame(): void {
  const dt = Math.min(0.05, clock.getDelta());
  for (let i = flights.length - 1; i >= 0; i--) {
    const f = flights[i];
    f.t += dt / FLY_S;
    const k = Math.min(1, f.t);
    f.ball.position.lerpVectors(f.from, f.to, k);
    f.ball.position.y += Math.sin(k * Math.PI) * 0.9;
    if (k >= 1) {
      scene.remove(f.ball);
      burst(f.to, f.result);
      flights.splice(i, 1);
    }
  }
  for (let i = bursts.length - 1; i >= 0; i--) {
    const b = bursts[i];
    b.t += dt;
    b.v.y -= 4 * dt;
    b.mesh.position.addScaledVector(b.v, dt * 0.6);
    (b.mesh.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 1 - b.t * 1.6);
    if (b.t > 0.65) {
      scene.remove(b.mesh);
      bursts.splice(i, 1);
    }
  }
  // The flat view draws nothing here: the 3D table rests until it is shown again.
  if (mode !== '3d') return;
  for (const figure of figures.values()) figure.player.update(dt, 0, 0, 0);
  renderer.render(scene, camera);
}

document.title = text('Battleship');
document.querySelector('#boot')?.remove();
resize();
/** The hint or the buttons grew after the board was drawn: the flat board is drawn again for the room left (M446). */
function refit(): void {
  placePanels();
  if (client.current && mode === 'flat') drawFlat(client.current);
}
if (typeof ResizeObserver !== 'undefined') new ResizeObserver(refit).observe(document.querySelector('.hud')!);
// One frame that throws must not stop the table (aisuka M198).
everyFrame(frame);
client.run();
