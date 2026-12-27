/**
 * Reversi: a green board with discs dark on one face and light on the
 * other, seen from the person's side. Tap a lit cell; the disc drops in and
 * the ones it outflanks flip over one after another. The little players of
 * each side stand at the near and far edges. The table protocol, the lobby
 * and a friend's companion are the shared `official/_table` code.
 *
 * «2D / 3D» (roadmap 6.5.7): a phone held upright starts on the flat board,
 * seen from above with cells a finger can hit; a tablet and a PC start in
 * 3D. The seat tags and the «who is winning» bar (discs on each side) stand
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
import { SIZE, canPlace, cellAt, cellName, flatCell, flatOrder, homeNews, mySide, newMove, sideOf, standingNumbers } from './logic.ts';
import { text } from './words.ts';

declare global {
  interface Window {
    aiko: Aiko;
  }
}

const aiko = window.aiko;
const sounds = new Sounds();
let soundOn = recall('aiko.reversi.sound') !== 'off';
let mode: ViewMode = chosenView('reversi', window.innerWidth, window.innerHeight);
document.body.dataset.view = mode;
const TILE = 0.36;
const BOARD = TILE * SIZE;
const DISC_R = TILE * 0.4;
const DISC_H = 0.05;

// ---- scene ------------------------------------------------------------------------------

const canvas = document.querySelector<HTMLCanvasElement>('#board')!;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
scene.add(new THREE.HemisphereLight('#f2f5ef', '#1a1c1a', 1.4));
const sun = new THREE.DirectionalLight('#ffffff', 1.5);
sun.position.set(2, 7, 3);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
scene.add(sun);

function feltTexture(): THREE.Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 512;
  const g = c.getContext('2d')!;
  g.fillStyle = '#2f7a4f';
  g.fillRect(0, 0, 512, 512);
  g.strokeStyle = 'rgba(10,30,18,0.8)';
  g.lineWidth = 3;
  for (let i = 0; i <= SIZE; i++) {
    g.beginPath();
    g.moveTo(i * 64, 0);
    g.lineTo(i * 64, 512);
    g.moveTo(0, i * 64);
    g.lineTo(512, i * 64);
    g.stroke();
  }
  g.fillStyle = 'rgba(10,30,18,0.9)';
  for (const [x, y] of [[2, 2], [6, 2], [2, 6], [6, 6]]) {
    g.beginPath();
    g.arc(x * 64, y * 64, 6, 0, Math.PI * 2);
    g.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

const frame3d = new THREE.Mesh(new THREE.BoxGeometry(BOARD + 0.3, 0.14, BOARD + 0.3), new THREE.MeshStandardMaterial({ color: '#4a3020', roughness: 0.6 }));
frame3d.position.y = -0.08;
frame3d.receiveShadow = true;
scene.add(frame3d);
const surface = new THREE.Mesh(new THREE.PlaneGeometry(BOARD, BOARD), new THREE.MeshStandardMaterial({ map: feltTexture(), roughness: 0.9 }));
surface.rotation.x = -Math.PI / 2;
surface.position.y = 0.001;
surface.receiveShadow = true;
scene.add(surface);

function resize(): void {
  const w = window.innerWidth;
  const h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  // Steep (about 65 degrees down, it was 55), as Battleship's (6.5.7): the far
  // cells no longer shrink; the tags and the bar take the top, so the board sits lower.
  const distance = camera.aspect < 0.8 ? Math.max(9.4, 9.4 * (0.52 / camera.aspect)) : camera.aspect < 1.2 ? 7.6 : 6.8;
  camera.position.set(0, distance * 0.9, distance * 0.42);
  camera.lookAt(0, 0, -0.15);
  camera.updateProjectionMatrix();
  placePanels();
  if (client?.current && mode === 'flat') drawFlat(client.current, null);
}
window.addEventListener('resize', resize);

/** A cell's centre, seen from `side`: that side's row 0 is the far edge for side 0, the near one for side 1. */
function cellSpot(cell: number[], side: number, y = 0): THREE.Vector3 {
  const [r, c] = side === 0 ? cell : [SIZE - 1 - cell[0], SIZE - 1 - cell[1]];
  return new THREE.Vector3(-BOARD / 2 + (c + 0.5) * TILE, y, -BOARD / 2 + (r + 0.5) * TILE);
}

// ---- discs ------------------------------------------------------------------------------

const discs = new THREE.Group();
scene.add(discs);
const dots = new THREE.Group();
scene.add(dots);
const darkMaterial = new THREE.MeshStandardMaterial({ color: '#1f1d1c', roughness: 0.4 });
const lightMaterial = new THREE.MeshStandardMaterial({ color: '#f3efe6', roughness: 0.4 });
const dotMaterial = new THREE.MeshBasicMaterial({ color: '#f2c94c', transparent: true, opacity: 0.55, depthWrite: false });

/** A disc: dark face up when `side` is 0, light when 1. */
function disc(side: number): THREE.Group {
  const group = new THREE.Group();
  const top = new THREE.Mesh(new THREE.CylinderGeometry(DISC_R, DISC_R, DISC_H / 2, 32), darkMaterial);
  top.position.y = DISC_H / 4;
  const bottom = new THREE.Mesh(new THREE.CylinderGeometry(DISC_R, DISC_R, DISC_H / 2, 32), lightMaterial);
  bottom.position.y = -DISC_H / 4;
  top.castShadow = bottom.castShadow = true;
  group.add(top, bottom);
  group.rotation.x = side === 0 ? 0 : Math.PI;
  return group;
}

interface Flip {
  disc: THREE.Group;
  from: number;
  to: number;
  delay: number;
  t: number;
  drop?: boolean;
}
const flips: Flip[] = [];

function drawBoard(state: TableState, before: TableState | null): void {
  discs.clear();
  dots.clear();
  const v = state.view;
  if (!v.board) return;
  const me = mySide(state);
  const move = newMove(before, state);
  const turned = new Set<string>(((move?.turned ?? []) as number[][]).map((c) => c.join()));
  (v.board as number[][]).forEach((row, r) =>
    row.forEach((owner, c) => {
      if (owner < 0) return;
      const d = disc(owner);
      d.position.copy(cellSpot([r, c], me, DISC_H / 2 + 0.002));
      discs.add(d);
      const key = `${r},${c}`;
      if (move && move.cell[0] === r && move.cell[1] === c) {
        flips.push({ disc: d, from: d.rotation.x, to: d.rotation.x, delay: 0, t: 0, drop: true });
        d.position.y = 0.8;
      } else if (turned.has(key)) {
        // Turned discs flip in order of their distance from the new one.
        const far = Math.max(Math.abs(r - move!.cell[0]), Math.abs(c - move!.cell[1]));
        const to = d.rotation.x;
        d.rotation.x = to + Math.PI;
        flips.push({ disc: d, from: to + Math.PI, to: to + 2 * Math.PI, delay: 0.25 + far * 0.08, t: 0 });
      }
    })
  );
  if (move) {
    if (soundOn) sounds.play('place', 0.6, 0.4);
    const mover = figures.get(move.seat as string);
    mover?.player.react('hop');
  }
  if (myTurn(state)) {
    for (const cell of (state.legal[state.me]?.place ?? []) as number[][]) {
      const dot = new THREE.Mesh(new THREE.CircleGeometry(TILE * 0.14, 20), dotMaterial);
      dot.rotation.x = -Math.PI / 2;
      dot.position.copy(cellSpot(cell, me, 0.004));
      dots.add(dot);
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
    const spread = (Math.max(0, team.indexOf(seat.id)) - (team.length - 1) / 2) * 0.6;
    const edge = BOARD / 2 + 0.5;
    if (side < 0) figure.at.set((k - (state.seats.length - 1) / 2) * 0.7, 0, edge);
    else figure.at.set(spread, 0, side === me ? edge : -edge);
    figure.player.root.position.copy(figure.at);
    figure.player.root.lookAt(figure.at.x, 0, 0);
  });
}

// ---- seat tags and the «who is winning» bar, under the hint ---------------------------

const standingBox = document.querySelector<HTMLDivElement>('#standing')!;
const leadBar = document.querySelector<HTMLDivElement>('#lead')!;
const tagsMine = document.querySelector<HTMLDivElement>('#tags-mine')!;
const tagsTheirs = document.querySelector<HTMLDivElement>('#tags-theirs')!;

/** Each seat's tag (name, colour, discs), your side left and theirs right, in a row under the hint: never on the board. */
function drawTags(state: TableState): void {
  const v = state.view;
  const me = mySide(state);
  tagsMine.innerHTML = '';
  tagsTheirs.innerHTML = '';
  for (const seat of state.seats) {
    const tag = document.createElement('div');
    tag.className = 'seat';
    const name = document.createElement('strong');
    name.textContent = seatName(seat, text) + (seat.id === state.me ? ` (${text('you')})` : '');
    tag.append(name);
    const side = sideOf(state, seat.id);
    if (v.counts && side >= 0) {
      const info = document.createElement('span');
      info.textContent = `${side === 0 ? '●' : '○'} ${text('Discs: {n}', { n: v.counts[side] })}`;
      tag.append(info);
    }
    tag.classList.toggle('waiting', state.waiting.includes(seat.id));
    (side >= 0 && side !== me ? tagsTheirs : tagsMine).append(tag);
  }
}

/** The bar: discs on each side, the very counts she is told. */
function drawStanding(state: TableState): void {
  const numbers = state.playing || state.view.over ? standingNumbers(state) : null;
  leadBar.hidden = !numbers;
  if (numbers) drawLead(leadBar, numbers.mine, numbers.theirs, text('Discs: yours {mine}, theirs {theirs}', numbers));
  standingBox.hidden = !state.seats.length;
}

/** The bar and tags go just under the hint and the buttons; the flat board fills the rest. */
function placePanels(): void {
  const hud = document.querySelector('.hud')!.getBoundingClientRect();
  const tools = document.querySelector('.tools')!.getBoundingClientRect();
  standingBox.style.top = `${Math.max(hud.bottom, tools.bottom) + 8}px`;
  const top = standingBox.hidden ? Math.max(hud.bottom, tools.bottom) : standingBox.getBoundingClientRect().bottom;
  const bottom = document.querySelector('.bottom')!.getBoundingClientRect();
  flat.style.top = `${top + 14}px`;
  flat.style.bottom = `${window.innerHeight - (bottom.height > 0 ? bottom.top : window.innerHeight - 12) + 14}px`;
}

// ---- the flat view ------------------------------------------------------------------

const flat = document.querySelector<HTMLDivElement>('#flat')!;

/** The board from above, as the 3D one shows it from your side: a lit cell is one tap to place. */
function drawFlat(state: TableState, before: TableState | null): void {
  flat.innerHTML = '';
  if (mode !== 'flat' || !state.view.board) return;
  placePanels();
  const rect = flat.getBoundingClientRect();
  const size = flatCell(rect.width - 28, rect.height);
  const me = mySide(state);
  const board = state.view.board as number[][];
  const move = newMove(before, state);
  const last = state.view.last as Record<string, any> | undefined;
  const turned = new Set<string>(((move?.turned ?? []) as number[][]).map((c) => c.join()));
  const placing = myTurn(state);
  const grid = document.createElement('div');
  grid.className = 'grid';
  grid.style.gridTemplateColumns = `repeat(${SIZE}, ${size}px)`;
  grid.style.gridTemplateRows = `repeat(${SIZE}, ${size}px)`;
  flatOrder(me).forEach((cell, i) => {
    const node = document.createElement('button');
    node.type = 'button';
    node.className = 'cell';
    node.dataset.noRipple = '';
    node.dataset.cell = cell.join();
    const name = cellName(cell);
    node.setAttribute('aria-label', name);
    if (i >= SIZE * (SIZE - 1)) node.append(coord('file', name[0]));
    if (i % SIZE === 0) node.append(coord('rank', name.slice(1)));
    const owner = board[cell[0]][cell[1]];
    if (owner >= 0) {
      const d = document.createElement('i');
      d.className = `disc d${owner}`;
      node.append(d);
    }
    if (last?.cell && last.cell[0] === cell[0] && last.cell[1] === cell[1]) node.classList.add('new');
    if (turned.has(cell.join())) node.classList.add('turned');
    const can = placing && canPlace(state, cell);
    if (can) node.classList.add('can');
    node.disabled = !can;
    node.addEventListener('click', () => {
      sounds.unlock();
      place(cell);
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

/** Place a disc on `cell`, from either view, when the rules allow it there. */
function place(cell: [number, number]): void {
  const state = client.current;
  if (!state || !myTurn(state) || !canPlace(state, cell)) return;
  void client.send({ op: 'act', seat: state.me, action: 'place', cell });
}

// ---- the status line ------------------------------------------------------------------------

const status = document.querySelector<HTMLSpanElement>('#status')!;
const soundButton = document.querySelector<HTMLButtonElement>('[data-sound]')!;

function showSound(): void {
  soundButton.textContent = text(soundOn ? 'Sound: on' : 'Sound: off');
  soundButton.setAttribute('aria-pressed', String(soundOn));
}
soundButton.addEventListener('click', () => {
  soundOn = !soundOn;
  keep('aiko.reversi.sound', soundOn ? 'on' : 'off');
  sounds.unlock();
  showSound();
});
showSound();

function statusLine(state: TableState): string {
  const v = state.view;
  const names = Object.fromEntries(state.seats.map((s) => [s.id, seatName(s, text)]));
  if (v.over) {
    const score = `${v.counts[0]}:${v.counts[1]}`;
    if (v.winner === -2) return `${text('Draw')} · ${score}`;
    return `${text(v.winner === mySide(state) ? 'Your side won' : 'Your side lost')} · ${score}`;
  }
  if (!state.playing) return text('Waiting for players');
  const passed = v.last?.passed && v.last.side === v.turn ? `${text('No move: the turn passes')} · ` : '';
  if (myTurn(state)) return passed + text('Your move: tap a lit cell');
  return passed + text('{name} is thinking…', { name: state.waiting.map((s) => names[s]).join(', ') });
}

function show(state: TableState, before: TableState | null): void {
  layoutFigures(state);
  drawBoard(state, before);
  drawTags(state);
  drawStanding(state);
  status.textContent = statusLine(state);
  drawFlat(state, before);
  const v = state.view;
  if (v.over && !before?.view.over && before) {
    for (const [id, figure] of figures) figure.player.react(v.winner === -2 ? 'hop' : sideOf(state, id) === v.winner ? 'cheer' : 'sad');
    if (soundOn) sounds.play(v.winner === mySide(state) ? 'win' : 'lose', 0.7, 1);
  }
}

const client = new TableClient(aiko, { key: 'reversi', text, show, news: homeNews });

// ---- «2D / 3D» ------------------------------------------------------------------------

const viewButton = document.querySelector<HTMLButtonElement>('#view')!;
drawViewButton(viewButton, mode, text);
viewButton.addEventListener('click', () => {
  sounds.unlock();
  mode = switchView('reversi', mode);
  document.body.dataset.view = mode;
  drawViewButton(viewButton, mode, text);
  if (client.current) show(client.current, client.current);
});

// ---- taps -----------------------------------------------------------------------------------

const ray = new THREE.Raycaster();
const pointer = new THREE.Vector2();

canvas.addEventListener('pointerup', (event) => {
  const state = client.current;
  if (mode !== '3d' || !state || !myTurn(state)) return;
  sounds.unlock();
  const rect = canvas.getBoundingClientRect();
  pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
  ray.setFromCamera(pointer, camera);
  const hit = ray.intersectObject(surface)[0];
  if (!hit) return;
  const seen = cellAt(hit.point.x, hit.point.z, TILE);
  if (!seen) return;
  const cell: [number, number] = mySide(state) === 0 ? seen : [SIZE - 1 - seen[0], SIZE - 1 - seen[1]];
  place(cell);
});

// ---- the loop -------------------------------------------------------------------------------

const clock = new THREE.Clock();
const FLIP_S = 0.35;

function loop(): void {
  const dt = Math.min(0.05, clock.getDelta());
  for (let i = flips.length - 1; i >= 0; i--) {
    const f = flips[i];
    if (f.delay > 0) {
      f.delay -= dt;
      continue;
    }
    f.t += dt / FLIP_S;
    const k = Math.min(1, f.t);
    if (f.drop) f.disc.position.y = DISC_H / 2 + 0.002 + (1 - k * k) * 0.8;
    else {
      f.disc.rotation.x = f.from + (f.to - f.from) * k;
      f.disc.position.y = DISC_H / 2 + 0.002 + Math.sin(k * Math.PI) * 0.18;
    }
    if (k >= 1) {
      if (!f.drop && soundOn) sounds.play('check', 0.15, 0.15);
      flips.splice(i, 1);
    }
  }
  // The flat view draws nothing here: the 3D table rests until it is shown again.
  if (mode !== '3d') return;
  for (const figure of figures.values()) figure.player.update(dt, 0, 0, 0);
  renderer.render(scene, camera);
}

document.title = text('Reversi');
document.querySelector('#boot')?.remove();
resize();
/** The hint or the buttons grew after the board was drawn: the flat board is drawn again for the room left (M446). */
function refit(): void {
  placePanels();
  if (client.current && mode === 'flat') drawFlat(client.current, null);
}
if (typeof ResizeObserver !== 'undefined') new ResizeObserver(refit).observe(document.querySelector('.hud')!);
// One frame that throws must not stop the table (aisuka M198).
everyFrame(loop);
client.run();
