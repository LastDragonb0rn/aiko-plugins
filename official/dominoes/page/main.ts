/**
 * Dominoes: a round table with the line of tiles laid out in the middle,
 * turning at the edges like on a real table. Each player's tiles stand in
 * front of them face down; the person's own are buttons under the table.
 * Tap a tile that fits; when it fits both ends, pick the end. The table
 * protocol, the lobby and a friend's companion are the shared
 * `official/_table` code.
 */
import * as THREE from 'three';

import { Player } from '../../chess/page/player';
import { Sounds } from '../../chess/page/sounds';
import { everyFrame } from '../../chess/page/loop';
import { keep, recall } from '../../_table/store.ts';
import { TableClient, type Aiko } from '../../_table/client.ts';
import { figureFor, placeLabel } from '../../_table/figures.ts';
import type { Seat, TableState } from '../../_table/seats.ts';
import { aroundMe, myTurn, seatAngles, seatName } from '../../_table/seats.ts';
import { PIPS, endsFor, homeNews, layout, newMove, places, type Tile } from './logic.ts';
import { text } from './words.ts';

declare global {
  interface Window {
    aiko: Aiko;
  }
}

const aiko = window.aiko;
const sounds = new Sounds();
let soundOn = recall('aiko.dominoes.sound') !== 'off';
const RX = 2.2;
const RZ = 1.4;

// ---- scene ------------------------------------------------------------------------------

const canvas = document.querySelector<HTMLCanvasElement>('#board')!;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 100);
scene.add(new THREE.HemisphereLight('#f4f1ea', '#1c1a1f', 1.4));
const sun = new THREE.DirectionalLight('#ffffff', 1.6);
sun.position.set(2, 6, 3);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
scene.add(sun);

const felt = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 0.12, 64), new THREE.MeshStandardMaterial({ color: '#6b4a2f', roughness: 0.7 }));
felt.scale.set(RX, 1, RZ);
felt.position.y = -0.06;
felt.receiveShadow = true;
scene.add(felt);
const top = new THREE.Mesh(new THREE.CircleGeometry(1, 64), new THREE.MeshStandardMaterial({ color: '#2b5e48', roughness: 0.95 }));
top.rotation.x = -Math.PI / 2;
top.scale.set(RX - 0.12, RZ - 0.12, 1);
top.position.y = 0.001;
top.receiveShadow = true;
scene.add(top);

function resize(): void {
  const w = window.innerWidth;
  const h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  const distance = camera.aspect < 0.8 ? 8.2 : camera.aspect < 1.2 ? 6.4 : 5.4;
  camera.position.set(0, distance * 0.85, distance * 0.55);
  camera.lookAt(0, -0.3, 0.25);
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

// ---- tiles ------------------------------------------------------------------------------

const faces = new Map<string, THREE.Texture>();
const ivory = new THREE.MeshStandardMaterial({ color: '#f1ece0', roughness: 0.35 });
const back = new THREE.MeshStandardMaterial({ color: '#1d1c1b', roughness: 0.4 });

function faceTexture(t: Tile): THREE.Texture {
  const key = t.join(':');
  const known = faces.get(key);
  if (known) return known;
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 128;
  const g = c.getContext('2d')!;
  g.fillStyle = '#f6f3ea';
  g.fillRect(0, 0, 256, 128);
  g.fillStyle = '#8f8778';
  g.fillRect(126, 14, 4, 100);
  g.fillStyle = '#23211e';
  t.forEach((n, half) => {
    for (const at of PIPS[n]) {
      const x = half * 128 + 28 + (at % 3) * 36;
      const y = 28 + Math.floor(at / 3) * 36;
      g.beginPath();
      g.arc(x, y, 11, 0, Math.PI * 2);
      g.fill();
    }
  });
  const texture = new THREE.CanvasTexture(c);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  faces.set(key, texture);
  return texture;
}

/** A tile `unit` wide and two long, face up showing `t` (its first number on -x), or face down with no `t`. */
function tileMesh(unit: number, t?: Tile): THREE.Mesh {
  const face = t ? new THREE.MeshStandardMaterial({ map: faceTexture(t), roughness: 0.35 }) : back;
  // Box faces: +x, -x, +y (top), -y, +z, -z.
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(unit * 2, unit * 0.32, unit), [ivory, ivory, face, back, ivory, ivory]);
  mesh.castShadow = true;
  return mesh;
}

const dynamic = new THREE.Group();
scene.add(dynamic);
interface Drop {
  mesh: THREE.Object3D;
  y: number;
  t: number;
}
const drops: Drop[] = [];

function seatSpot(angle: number, scale: number): THREE.Vector3 {
  return new THREE.Vector3(Math.sin(angle) * RX * scale, 0, Math.cos(angle) * RZ * scale);
}

function drawTable(state: TableState, before: TableState | null): void {
  dynamic.clear();
  const v = state.view;
  if (!v.order) return;
  // The line, scaled to fit the middle of the table.
  const { laid, ends } = layout((v.chain ?? []) as Tile[], v.origin ?? 0);
  let minX = -1, maxX = 1, minZ = -1, maxZ = 1;
  for (const l of laid) {
    minX = Math.min(minX, l.x - 1);
    maxX = Math.max(maxX, l.x + 1);
    minZ = Math.min(minZ, l.z - 1);
    maxZ = Math.max(maxZ, l.z + 1);
  }
  const unit = Math.min(0.15, (RX * 1.3) / (maxX - minX), (RZ * 0.95) / (maxZ - minZ));
  const cx = (minX + maxX) / 2;
  const cz = (minZ + maxZ) / 2;
  const at = (x: number, z: number, y = 0) => new THREE.Vector3((x - cx) * unit, y, (z - cz) * unit - 0.05);
  const move = newMove(before, state);
  const fresh = move?.action === 'place' ? (move.end === 'left' ? 0 : (v.chain as Tile[]).length - 1) : -1;
  for (const l of laid) {
    const mesh = tileMesh(unit, l.tile);
    mesh.position.copy(at(l.x, l.z, unit * 0.16 + 0.002));
    mesh.rotation.y = l.rot;
    dynamic.add(mesh);
    if (l.index === fresh) {
      drops.push({ mesh, y: mesh.position.y, t: 0 });
      mesh.position.y += 0.7;
    }
  }
  // Where a chosen tile may go: lit spots at the ends.
  if (chosen && v.chain?.length) {
    for (const end of endsFor(state, chosen)) {
      const [x, z] = ends[end];
      const spot = new THREE.Mesh(new THREE.CircleGeometry(unit * 0.8, 24), new THREE.MeshBasicMaterial({ color: '#f2c94c', transparent: true, opacity: 0.6 }));
      spot.rotation.x = -Math.PI / 2;
      spot.position.copy(at(x, z, 0.004));
      dynamic.add(spot);
    }
  }
  // Every other player's tiles stand in front of them; at the end they lie face up.
  const order = aroundMe(state.seats, state.me);
  const angles = seatAngles(order.length);
  const small = 0.11;
  order.forEach((seat, i) => {
    if (seat.id === state.me && !v.over) return;
    const shown = (v.hands?.[seat.id] ?? null) as Tile[] | null;
    const count = shown ? shown.length : (v.counts?.[seat.id] ?? 0);
    const spot = seatSpot(angles[i], 0.68);
    for (let k = 0; k < count; k++) {
      const mesh = tileMesh(small, shown ? shown[k] : undefined);
      const along = (k - (count - 1) / 2) * small * 1.2;
      const tangent = new THREE.Vector3(Math.cos(angles[i]), 0, -Math.sin(angles[i]));
      mesh.position.set(spot.x + tangent.x * along, shown ? small * 0.16 : small, spot.z + tangent.z * along);
      if (shown) mesh.rotation.y = angles[i];
      else {
        // Standing on its end, its face towards its owner, its back to the table.
        const outward = new THREE.Vector3(Math.sin(angles[i]), 0, Math.cos(angles[i]));
        mesh.setRotationFromMatrix(new THREE.Matrix4().makeBasis(new THREE.Vector3(0, 1, 0), outward, tangent));
      }
      dynamic.add(mesh);
    }
  });
  // The boneyard: a small pile at the side.
  for (let k = 0; k < Math.min(v.boneyard ?? 0, 14); k++) {
    const mesh = tileMesh(small);
    mesh.position.set(RX * 0.78 + (k % 2) * small * 1.1, small * 0.16 + Math.floor(k / 2) * small * 0.33, -RZ * 0.15 + (k % 2 ? 0.02 : 0));
    mesh.rotation.y = Math.PI / 2 + (k % 3) * 0.05;
    mesh.rotateX(Math.PI);
    dynamic.add(mesh);
  }
  if (move && soundOn) sounds.play(move.action === 'place' ? 'place' : move.action === 'draw' ? 'slide' : 'step', 0.6, 0.4);
  if (move) figures.get(move.seat as string)?.player.react('hop');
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
  const order = aroundMe(state.seats, state.me);
  const angles = seatAngles(order.length);
  const ids = new Set(order.map((s) => s.id));
  for (const [id, figure] of figures) {
    if (!ids.has(id)) {
      scene.remove(figure.player.root);
      figure.label.remove();
      figures.delete(id);
    }
  }
  order.forEach((seat: Seat, i) => {
    let figure = figures.get(seat.id);
    if (!figure) {
      const player = figureFor(seat, aiko);
      player.root.scale.setScalar(0.75);
      scene.add(player.root);
      const label = document.createElement('div');
      label.className = 'seat';
      labels.appendChild(label);
      figure = { player, label, at: new THREE.Vector3() };
      figures.set(seat.id, figure);
    }
    figure.at = seatSpot(angles[i], 1.16);
    figure.player.root.position.copy(figure.at);
    figure.player.root.lookAt(0, 0, 0);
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
    if (v.counts?.[seat.id] !== undefined) {
      const info = document.createElement('span');
      const score = v.scores?.[seat.id] ? ` · ${text('Points: {n}', { n: v.scores[seat.id] })}` : '';
      info.textContent = text('Tiles: {n}', { n: v.counts[seat.id] }) + score;
      figure.label.append(info);
    }
    figure.label.classList.toggle('waiting', state.waiting.includes(seat.id));
  }
}

// ---- the person's tiles and buttons ---------------------------------------------------

const handBox = document.querySelector<HTMLDivElement>('#hand')!;
const actions = document.querySelector<HTMLDivElement>('#actions')!;
const status = document.querySelector<HTMLSpanElement>('#status')!;
const soundButton = document.querySelector<HTMLButtonElement>('[data-sound]')!;
let chosen: Tile | null = null;

function showSound(): void {
  soundButton.textContent = text(soundOn ? 'Sound: on' : 'Sound: off');
  soundButton.setAttribute('aria-pressed', String(soundOn));
}
soundButton.addEventListener('click', () => {
  soundOn = !soundOn;
  keep('aiko.dominoes.sound', soundOn ? 'on' : 'off');
  sounds.unlock();
  showSound();
});
showSound();

function button(label: string, onClick: () => void): HTMLButtonElement {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = label;
  b.addEventListener('click', () => {
    sounds.unlock();
    onClick();
  });
  return b;
}

function tileButton(t: Tile, playable: boolean): HTMLButtonElement {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = `tile${playable ? ' playable' : ''}${chosen && chosen[0] === t[0] && chosen[1] === t[1] ? ' chosen' : ''}`;
  b.setAttribute('aria-label', t.join(':'));
  for (const n of t) {
    const half = document.createElement('i');
    for (let cell = 0; cell < 9; cell++) {
      const dot = document.createElement(PIPS[n].includes(cell) ? 'b' : 'span');
      dot.style.gridArea = `${Math.floor(cell / 3) + 1} / ${(cell % 3) + 1}`;
      half.appendChild(dot);
    }
    b.appendChild(half);
  }
  b.disabled = !playable;
  b.addEventListener('click', () => pick(t));
  return b;
}

function put(t: Tile, end: 'left' | 'right'): void {
  chosen = null;
  void client.send({ op: 'act', seat: client.current!.me, action: 'place', tile: t, end });
}

function pick(t: Tile): void {
  const state = client.current;
  if (!state) return;
  sounds.unlock();
  const ends = endsFor(state, t);
  if (ends.length === 1) return put(t, ends[0]);
  if (ends.length > 1) {
    chosen = t;
    show(state, state);
  }
}

function drawHand(state: TableState): void {
  handBox.innerHTML = '';
  actions.innerHTML = '';
  const v = state.view;
  const mine = (v.hands?.[state.me] ?? []) as Tile[];
  if (!state.playing) {
    chosen = null;
    return;
  }
  const turn = myTurn(state);
  const fits = new Set(places(state).map((p) => p.tile.join(':')));
  for (const t of mine) handBox.appendChild(tileButton(t, Boolean(turn) && fits.has(t.join(':'))));
  if (!turn) return;
  const legal = state.legal[state.me];
  if (chosen) {
    actions.appendChild(button(text('On the left'), () => put(chosen!, 'left')));
    actions.appendChild(button(text('On the right'), () => put(chosen!, 'right')));
  }
  if (legal.draw) actions.appendChild(button(text('Take a tile'), () => void client.send({ op: 'act', seat: state.me, action: 'draw' })));
  if (legal.pass) actions.appendChild(button(text('Pass'), () => void client.send({ op: 'act', seat: state.me, action: 'pass' })));
}

function statusLine(state: TableState): string {
  const v = state.view;
  const names = Object.fromEntries(state.seats.map((s) => [s.id, seatName(s, text)]));
  const pile = v.boneyard !== undefined && !v.over ? ` · ${text('Boneyard: {n}', { n: v.boneyard })}` : '';
  if (v.over) {
    const winners = (v.winners ?? []) as string[];
    if (winners.length !== 1) return text('Nobody can move: a shared win');
    if (winners[0] === state.me) return text('You won (+{n})', { n: v.points });
    return text('Round: {name} (+{n})', { name: names[winners[0]] ?? '', n: v.points });
  }
  if (!state.playing) return text('Waiting for players');
  const turn = myTurn(state);
  if (turn) {
    const legal = state.legal[state.me];
    if (chosen) return text('Which end?');
    if (legal.draw) return text('Nothing fits: take from the boneyard') + pile;
    if (legal.pass) return text('Nothing fits: pass');
    if (v.first) return text('Your move: start with {tile}', { tile: (v.first as Tile).join(':') });
    return text('Your move: tap a tile') + pile;
  }
  return text('{name} is thinking…', { name: state.waiting.map((s) => names[s]).join(', ') }) + pile;
}

function show(state: TableState, before: TableState | null): void {
  if (!myTurn(state)) chosen = null;
  layoutFigures(state);
  drawTable(state, before);
  drawLabels(state);
  drawHand(state);
  status.textContent = statusLine(state);
  const v = state.view;
  if (v.over && before && !before.view.over) {
    for (const [id, figure] of figures) figure.player.react((v.winners ?? []).includes(id) ? 'cheer' : 'sad');
    if (soundOn) sounds.play((v.winners ?? []).includes(state.me) ? 'win' : 'lose', 0.7, 1);
  }
}

const client = new TableClient(aiko, { key: 'dominoes', text, show, news: homeNews });

// ---- the loop -------------------------------------------------------------------------------

const clock = new THREE.Clock();
const projected = new THREE.Vector3();

function loop(): void {
  const dt = Math.min(0.05, clock.getDelta());
  for (let i = drops.length - 1; i >= 0; i--) {
    const d = drops[i];
    d.t = Math.min(1, d.t + dt / 0.35);
    d.mesh.position.y = d.y + (1 - d.t * d.t) * 0.7;
    if (d.t >= 1) {
      if (soundOn) sounds.play('check', 0.15, 0.15);
      drops.splice(i, 1);
    }
  }
  for (const figure of figures.values()) {
    figure.player.update(dt, 0, 0, 0);
    projected.copy(figure.at).setY(0.95).project(camera);
    placeLabel(figure.label, ((projected.x + 1) / 2) * window.innerWidth, ((1 - projected.y) / 2) * window.innerHeight);
  }
  renderer.render(scene, camera);
}

document.title = text('Dominoes');
document.querySelector('#boot')?.remove();
// One frame that throws must not stop the table (aisuka M198).
everyFrame(loop);
client.run();
