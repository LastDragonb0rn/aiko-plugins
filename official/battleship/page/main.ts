/**
 * Battleship: two seas on a table, your side's on the left with your ships,
 * the other side's on the right where you fire. The little players of each
 * side stand behind their sea; a shot flies from the shooter to the cell and
 * lands with a splash or a burst of fire. The table protocol, the lobby and
 * a friend's companion are the shared `official/_table` code.
 */
import * as THREE from 'three';

import { Player } from '../../chess/page/player';
import { Sounds } from '../../chess/page/sounds';
import { everyFrame } from '../../chess/page/loop';
import { keep, recall } from '../../_table/store.ts';
import { TableClient, type Aiko } from '../../_table/client.ts';
import { figureFor, placeLabel } from '../../_table/figures.ts';
import type { Seat, TableState } from '../../_table/seats.ts';
import { myTurn, seatName } from '../../_table/seats.ts';
import { SIZE, besideLabels, canFire, cellAt, cellName, clearOfSeas, homeNews, letters, mySide, newShot, sideOf, type Box } from './logic.ts';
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
  if (stacked !== wasStacked) {
    placeSeas();
    redraw();
  }
  // Seas one behind the other need the camera higher; a squarish screen, further back.
  // A tall phone needs it further still, or the row numbers fall off the sides (M179).
  const distance = stacked ? Math.max(8.6, 8.6 * (0.52 / camera.aspect)) : camera.aspect < 1.2 ? 7.6 : 5.6;
  camera.position.set(0, distance * 0.78, distance * 0.62);
  camera.lookAt(0, -0.3, 0.15);
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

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
  label: HTMLDivElement;
  at: THREE.Vector3;
}
const figures = new Map<string, Figure>();
const labels = document.querySelector<HTMLDivElement>('#labels')!;

function layoutFigures(state: TableState): void {
  const ids = new Set(state.seats.map((s) => s.id));
  for (const [id, figure] of figures) {
    if (!ids.has(id)) {
      scene.remove(figure.player.root);
      figure.label.remove();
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
      const label = document.createElement('div');
      label.className = 'seat';
      labels.appendChild(label);
      figure = { player, label, at: new THREE.Vector3() };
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

function drawLabels(state: TableState): void {
  const v = state.view;
  for (const seat of state.seats) {
    const figure = figures.get(seat.id);
    if (!figure) continue;
    figure.label.innerHTML = '';
    const name = document.createElement('strong');
    name.textContent = seatName(seat, text) + (seat.id === state.me ? ` (${text('you')})` : '');
    figure.label.append(name);
    const side = sideOf(state, seat.id);
    if (v.seas && side >= 0) {
      const info = document.createElement('span');
      info.textContent = text('Ships left: {n}', { n: v.seas[side].left });
      figure.label.append(info);
    }
    figure.label.classList.toggle('waiting', state.waiting.includes(seat.id));
  }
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
  }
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
  if (myTurn(state)) return word + text('Your shot: tap a cell on their sea');
  return word + text('{name} is aiming…', { name: waiting });
}

function show(state: TableState, before: TableState | null): void {
  layoutFigures(state);
  const shot = newShot(before, state);
  if (shot && before) {
    lastWord = `${cellName(shot.cell, lang)}: ${text(shot.result === 'miss' ? 'Miss' : shot.result === 'sunk' ? 'Sunk!' : 'Hit!')}`;
    fly(state, shot);
  }
  if (!state.playing) lastWord = '';
  drawSeas(state);
  drawLabels(state);
  drawActions(state);
  status.textContent = statusLine(state);
  const v = state.view;
  if (v.winner !== undefined && v.winner >= 0 && !(before && before.view.winner >= 0)) {
    for (const [id, figure] of figures) figure.player.react(sideOf(state, id) === v.winner ? 'cheer' : 'sad');
    if (soundOn) sounds.play(v.winner === mySide(state) ? 'win' : 'lose', 0.7, 1);
  }
}

const client = new TableClient(aiko, { key: 'battleship', text, show, news: homeNews });

/** Draw the last state again, after the seas moved (only ever called after load). */
function redraw(): void {
  if (client.current) show(client.current, client.current);
}

// ---- tapping the other sea ------------------------------------------------------------

const ray = new THREE.Raycaster();
const pointer = new THREE.Vector2();

function cellUnder(event: PointerEvent): [number, number] | null {
  const state = client.current;
  if (!state || !myTurn(state) || !state.legal[state.me]?.fire) return null;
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
const projected = new THREE.Vector3();
const corner = new THREE.Vector3();

/**
 * A sea's box on the screen, with its letters and numbers: the marks reach
 * 0.2 of a sea past its far and left edges. Without them a label sat on the
 * letters of your own sea (N8).
 */
function seaBox(left: boolean): Box {
  const c = seaCentre(left);
  const xs: number[] = [];
  const ys: number[] = [];
  for (const dx of [-1.4, 1]) {
    for (const dz of [-1.4, 1]) {
      corner.set(c.x + (dx * SEA) / 2, 0, c.z + (dz * SEA) / 2).project(camera);
      xs.push(((corner.x + 1) / 2) * window.innerWidth);
      ys.push(((1 - corner.y) / 2) * window.innerHeight);
    }
  }
  return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
}

/**
 * A seat label never lies over a sea, where it hid cells to fire at (aisuka
 * M179), nor over a label placed before it: on a phone both were pushed into
 * the gap between the seas and lay on top of each other (N5).
 */
function keepOffSeas(label: HTMLDivElement, taken: Box[], placedLabels: HTMLDivElement[]): void {
  const x = parseFloat(label.style.left);
  const y = parseFloat(label.style.top);
  const hud = document.querySelector('.hud')?.getBoundingClientRect();
  const bottomBar = document.querySelector('.bottom')?.getBoundingClientRect();
  const minTop = (hud?.bottom ?? 54) + 8;
  const maxBottom = (bottomBar && bottomBar.height > 0 ? bottomBar.top : window.innerHeight) - 8;
  const width = label.offsetWidth;
  const height = label.offsetHeight;
  const seas = [seaBox(true), seaBox(false)];
  const placed = clearOfSeas(x, y, width, height, [...seas, ...taken], minTop, maxBottom);
  if (placed !== y) label.style.top = `${placed}px`;
  // Still on a label placed before (no free row): beside it instead (M237).
  const { x: across, moved } = besideLabels(x, placed, width, height, taken, seas, window.innerWidth);
  if (across !== x) label.style.left = `${across}px`;
  if (moved) {
    const box = taken[moved.index];
    const half = (box.right - box.left) / 2;
    placedLabels[moved.index].style.left = `${moved.x}px`;
    taken[moved.index] = { ...box, left: moved.x - half, right: moved.x + half };
  }
  taken.push({ left: across - width / 2, right: across + width / 2, top: placed - height, bottom: placed });
  placedLabels.push(label);
}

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
  const taken: Box[] = [];
  const placedLabels: HTMLDivElement[] = [];
  for (const figure of figures.values()) {
    figure.player.update(dt, 0, 0, 0);
    projected.copy(figure.at).setY(0.95).project(camera);
    const x = ((projected.x + 1) / 2) * window.innerWidth;
    const y = ((1 - projected.y) / 2) * window.innerHeight;
    placeLabel(figure.label, x, y);
    keepOffSeas(figure.label, taken, placedLabels);
  }
  renderer.render(scene, camera);
}

document.title = text('Battleship');
document.querySelector('#boot')?.remove();
// One frame that throws must not stop the table (aisuka M198).
everyFrame(frame);
client.run();
