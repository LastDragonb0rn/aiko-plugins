/**
 * Reversi: a green board with discs dark on one face and light on the
 * other, seen from the person's side. Tap a lit cell; the disc drops in and
 * the ones it outflanks flip over one after another. The little players of
 * each side stand at the near and far edges. The table protocol, the lobby
 * and a friend's companion are the shared `official/_table` code.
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
import { SIZE, canPlace, cellAt, homeNews, mySide, newMove, sideOf } from './logic.ts';
import { text } from './words.ts';

declare global {
  interface Window {
    aiko: Aiko;
  }
}

const aiko = window.aiko;
const sounds = new Sounds();
let soundOn = recall('aiko.reversi.sound') !== 'off';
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
  const distance = camera.aspect < 0.8 ? 8.4 : camera.aspect < 1.2 ? 6.2 : 5.2;
  camera.position.set(0, distance * 0.82, distance * 0.58);
  camera.lookAt(0, -0.2, 0.15);
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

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
  const me = mySide(state);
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
    if (v.counts && side >= 0) {
      const info = document.createElement('span');
      info.textContent = `${side === 0 ? '●' : '○'} ${text('Discs: {n}', { n: v.counts[side] })}`;
      figure.label.append(info);
    }
    figure.label.classList.toggle('waiting', state.waiting.includes(seat.id));
  }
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
  drawLabels(state);
  status.textContent = statusLine(state);
  const v = state.view;
  if (v.over && !before?.view.over && before) {
    for (const [id, figure] of figures) figure.player.react(v.winner === -2 ? 'hop' : sideOf(state, id) === v.winner ? 'cheer' : 'sad');
    if (soundOn) sounds.play(v.winner === mySide(state) ? 'win' : 'lose', 0.7, 1);
  }
}

const client = new TableClient(aiko, { key: 'reversi', text, show, news: homeNews });

// ---- taps -----------------------------------------------------------------------------------

const ray = new THREE.Raycaster();
const pointer = new THREE.Vector2();

canvas.addEventListener('pointerup', (event) => {
  const state = client.current;
  if (!state || !myTurn(state)) return;
  sounds.unlock();
  const rect = canvas.getBoundingClientRect();
  pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
  ray.setFromCamera(pointer, camera);
  const hit = ray.intersectObject(surface)[0];
  if (!hit) return;
  const seen = cellAt(hit.point.x, hit.point.z, TILE);
  if (!seen) return;
  const cell: [number, number] = mySide(state) === 0 ? seen : [SIZE - 1 - seen[0], SIZE - 1 - seen[1]];
  if (canPlace(state, cell)) void client.send({ op: 'act', seat: state.me, action: 'place', cell });
});

// ---- the loop -------------------------------------------------------------------------------

const clock = new THREE.Clock();
const projected = new THREE.Vector3();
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
  for (const figure of figures.values()) {
    figure.player.update(dt, 0, 0, 0);
    projected.copy(figure.at).setY(0.95).project(camera);
    placeLabel(figure.label, ((projected.x + 1) / 2) * window.innerWidth, ((1 - projected.y) / 2) * window.innerHeight);
  }
  renderer.render(scene, camera);
}

document.title = text('Reversi');
document.querySelector('#boot')?.remove();
// One frame that throws must not stop the table (aisuka M198).
everyFrame(loop);
client.run();
