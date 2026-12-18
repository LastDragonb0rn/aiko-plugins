/**
 * The card table inside the Aiko app: poker or durak at one 3D table, with
 * little players standing around it: the person, her, friends who joined
 * from their own Aiko app and the companions they brought.
 *
 * The game lives in the cards plugin on the host's Core (`official/cards/
 * server`). This page shows the table, the person's own cards (never anyone
 * else's), and sends the person's moves with `aiko.call`. At a friend's table
 * with a companion (`aiko.table.companion`), it also plays her seat: it asks
 * the cards plugin on this device's own Core what she does
 * (`aiko.home({op: "decide"})`) and plays that move at the friend's table.
 */

import * as THREE from 'three';

import { AIKO, PERSON, Player } from '../../chess/page/player';
import type { Look } from '../../chess/page/player';
import { Sounds } from '../../chess/page/sounds';
import {
  aroundMe,
  cardFace,
  companionToMove,
  durakButtons,
  durakCardMove,
  homeNews,
  myTurn,
  pokerButtons,
  seatAngles,
} from './logic';
import type { Seat, TableState } from './logic';
import { text } from './words';

declare global {
  interface Window {
    aiko: {
      call(request: Record<string, unknown>): Promise<Record<string, unknown>>;
      home?(request: Record<string, unknown>): Promise<Record<string, unknown>>;
      lang: string;
      character?: { body: boolean; orb: string };
      /** Her own VRM, to wear at the table (D147); missing in an older app. */
      avatar?: () => Promise<ArrayBuffer | null>;
      table?: { guest: boolean; companion: boolean };
    };
  }
}

const GAME = (document.body.dataset.game === 'durak' ? 'durak' : 'poker') as 'poker' | 'durak';
const POLL_MS = 1000;
const FLY_MS = 380;
// Lowest a seat's name may sit, in px: below the status line and the sound button.
const LABEL_TOP = 110;
const aiko = window.aiko;
const guest = !!aiko.table?.guest;
const sounds = new Sounds();
let soundOn = localStorage.getItem('aiko.cards.sound') !== 'off';

// ---- scene ------------------------------------------------------------------------

const canvas = document.querySelector<HTMLCanvasElement>('#table')!;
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

const RX = 2.2; // the oval's half width
const RZ = 1.35; // and half depth
const felt = new THREE.Mesh(
  new THREE.CylinderGeometry(1, 1, 0.12, 64),
  new THREE.MeshStandardMaterial({ color: '#1f5b43', roughness: 0.95 })
);
felt.scale.set(RX, 1, RZ);
felt.receiveShadow = true;
scene.add(felt);
const rim = new THREE.Mesh(
  new THREE.TorusGeometry(1, 0.07, 12, 96),
  new THREE.MeshStandardMaterial({ color: '#5a3a24', roughness: 0.6 })
);
rim.rotation.x = Math.PI / 2;
rim.scale.set(RX + 0.03, RZ + 0.03, 1);
rim.position.y = 0.07;
scene.add(rim);

/** Cards, chips and the deck: rebuilt from the state, flying into place. */
const dynamic = new THREE.Group();
scene.add(dynamic);

function resize(): void {
  const w = window.innerWidth;
  const h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  // A narrow phone screen needs the camera further back to see the whole oval.
  const distance = camera.aspect < 0.8 ? 7.6 : camera.aspect < 1.2 ? 6 : 5;
  camera.position.set(0, distance * 0.82, distance * 0.62);
  camera.lookAt(0, -0.2, 0.25);
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

// ---- cards -------------------------------------------------------------------------

const CARD_W = 0.36;
const CARD_H = 0.5;
const textures = new Map<string, THREE.Texture>();

function cardTexture(card: string): THREE.Texture {
  const known = textures.get(card);
  if (known) return known;
  const c = document.createElement('canvas');
  c.width = 144;
  c.height = 200;
  const g = c.getContext('2d')!;
  g.fillStyle = card === '??' ? '#2c3e6b' : '#fbfaf7';
  g.beginPath();
  g.roundRect(2, 2, 140, 196, 14);
  g.fill();
  if (card === '??') {
    g.strokeStyle = '#d9c38a';
    g.lineWidth = 4;
    g.strokeRect(14, 14, 116, 172);
    for (let i = 0; i < 9; i++) {
      g.beginPath();
      g.arc(72, 100, 8 + i * 8, 0, Math.PI * 2);
      g.stroke();
    }
  } else {
    const face = cardFace(card);
    g.fillStyle = face.red ? '#c0262d' : '#17161b';
    g.font = 'bold 44px system-ui, sans-serif';
    g.fillText(face.rank, 12, 50);
    g.font = '40px system-ui, sans-serif';
    g.fillText(face.suit, 12, 92);
    g.font = '88px system-ui, sans-serif';
    g.textAlign = 'center';
    g.fillText(face.suit, 86, 168);
  }
  const texture = new THREE.CanvasTexture(c);
  texture.colorSpace = THREE.SRGBColorSpace;
  textures.set(card, texture);
  return texture;
}

function cardMesh(card: string): THREE.Mesh {
  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry(CARD_W, CARD_H),
    new THREE.MeshStandardMaterial({ map: cardTexture(card), roughness: 0.5, side: THREE.DoubleSide })
  );
  mesh.rotation.x = -Math.PI / 2;
  mesh.castShadow = true;
  return mesh;
}

/** Where each card stood last time, so a card that moves flies instead of jumping. */
let placed = new Map<string, THREE.Vector3>();
const DECK_AT = new THREE.Vector3(-RX * 0.62, 0.08, -RZ * 0.25);
const flights: { mesh: THREE.Object3D; from: THREE.Vector3; to: THREE.Vector3; t: number }[] = [];

function put(key: string, card: string, at: THREE.Vector3, turn = 0, lift = 0): void {
  const mesh = cardMesh(card);
  mesh.rotation.z = turn;
  const to = at.clone().setY(0.075 + lift);
  const from = placed.get(key) ?? DECK_AT.clone().setY(0.1);
  mesh.position.copy(from);
  dynamic.add(mesh);
  if (!from.equals(to)) flights.push({ mesh, from, to, t: 0 });
  else mesh.position.copy(to);
  next.set(key, to);
}
let next = new Map<string, THREE.Vector3>();

function chips(count: number, at: THREE.Vector3): void {
  const stacks = Math.min(6, Math.ceil(count / 100));
  const material = new THREE.MeshStandardMaterial({ color: '#d8b43e', roughness: 0.4, metalness: 0.2 });
  for (let s = 0; s < stacks; s++) {
    const height = Math.min(12, Math.max(2, Math.round(count / 60 / stacks)));
    for (let i = 0; i < height; i++) {
      const chip = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.018, 20), material);
      chip.position.set(at.x + (s - stacks / 2) * 0.14, 0.08 + i * 0.019, at.z);
      chip.castShadow = true;
      dynamic.add(chip);
    }
  }
}

// ---- little players -----------------------------------------------------------------

interface Figure {
  player: Player;
  label: HTMLDivElement;
  at: THREE.Vector3;
}
const figures = new Map<string, Figure>();
const labels = document.querySelector<HTMLDivElement>('#labels')!;
/** A friend: the person's figure with brown hair and a purple hoodie. */
const FRIEND: Look = { ...PERSON, skin: '#efd2bb', hair: '#6b4a2f', hairEnd: '#6b4a2f', top: '#7a5c8a', accent: '#5e4470' };

function seatSpot(angle: number, scale = 1.18): THREE.Vector3 {
  // Angle 0 is the near side, where the person stands.
  return new THREE.Vector3(Math.sin(angle) * RX * scale, 0, Math.cos(angle) * RZ * scale);
}

function figureFor(seat: Seat): Player {
  if (seat.kind === 'companion') {
    const own = seat.id === 'her' ? aiko.character : undefined;
    if (own && !own.body) return new Player({ orb: own.orb || '#4aa3ff' });
    if (!seat.body) return new Player({ orb: '#4aa3ff' });
    const figure = new Player(AIKO);
    // This device's own companion wears her own VRM; a friend's companion is her built figure.
    if (own && typeof aiko.avatar === 'function') {
      aiko
        .avatar()
        .then((model) => (model ? figure.wear(model) : undefined))
        .catch((error: unknown) => console.warn('Her VRM did not load; the built figure plays', error));
    }
    return figure;
  }
  return new Player(seat.id === 'owner' ? PERSON : FRIEND);
}

function layoutFigures(seats: Seat[]): void {
  const order = aroundMe(seats, current?.me ?? '');
  const angles = seatAngles(order.length);
  const ids = new Set(order.map((s) => s.id));
  for (const [id, figure] of figures) {
    if (!ids.has(id)) {
      scene.remove(figure.player.root);
      figure.label.remove();
      figures.delete(id);
    }
  }
  order.forEach((seat, i) => {
    let figure = figures.get(seat.id);
    if (!figure) {
      const player = figureFor(seat);
      player.root.scale.setScalar(0.75);
      scene.add(player.root);
      const label = document.createElement('div');
      label.className = 'seat';
      labels.appendChild(label);
      figure = { player, label, at: new THREE.Vector3() };
      figures.set(seat.id, figure);
    }
    figure.at = seatSpot(angles[i]);
    figure.player.root.position.copy(figure.at);
    figure.player.root.lookAt(0, 0, 0);
  });
}

// ---- the person's hand and buttons ---------------------------------------------------

const handBox = document.querySelector<HTMLDivElement>('#hand')!;
const actions = document.querySelector<HTMLDivElement>('#actions')!;
const status = document.querySelector<HTMLSpanElement>('#status')!;
const lobby = document.querySelector<HTMLDivElement>('#lobby')!;
const soundButton = document.querySelector<HTMLButtonElement>('[data-sound]')!;

function showSound(): void {
  soundButton.textContent = text(soundOn ? 'Sound: on' : 'Sound: off');
  soundButton.setAttribute('aria-pressed', String(soundOn));
}
soundButton.addEventListener('click', () => {
  soundOn = !soundOn;
  localStorage.setItem('aiko.cards.sound', soundOn ? 'on' : 'off');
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

function cardButton(card: string, playable: boolean, onClick: () => void): HTMLButtonElement {
  const face = cardFace(card);
  const b = document.createElement('button');
  b.type = 'button';
  b.className = `card${face.red ? ' red' : ''}${playable ? ' playable' : ''}`;
  b.innerHTML = `<b>${face.rank}</b><span>${face.suit}</span>`;
  b.disabled = !playable;
  b.addEventListener('click', onClick);
  return b;
}

// ---- talking to the plugin -----------------------------------------------------------

let current: TableState | null = null;
let busy = false;
let deciding = false;
const homeHost = () => current?.seats.find((s) => s.id === 'owner')?.name ?? '';

async function send(request: Record<string, unknown>): Promise<void> {
  if (busy) return;
  busy = true;
  try {
    const answer = (await aiko.call(request)) as unknown as TableState;
    show(answer);
  } catch (error) {
    status.textContent = String((error as Error).message ?? error);
  } finally {
    busy = false;
  }
}

async function sit(): Promise<void> {
  const name = (document.querySelector<HTMLInputElement>('#name')!.value || '').trim();
  localStorage.setItem('aiko.cards.name', name);
  const withHer = document.querySelector<HTMLInputElement>('#with-her')!.checked;
  let companion: unknown = withHer;
  if (guest) {
    companion = null;
    if (withHer && aiko.home) {
      try {
        const hello = await aiko.home({ op: 'hello' });
        companion = (hello.companion as Record<string, unknown>) ?? null;
      } catch {
        companion = null;
      }
    }
  }
  await send({ op: 'sit', name, companion });
}

/** At a friend's table: her move comes from this device's own Core. */
async function playCompanion(state: TableState): Promise<void> {
  const seat = companionToMove(state);
  if (!seat || deciding || !aiko.home) return;
  deciding = true;
  try {
    const decided = await aiko.home({
      op: 'decide',
      seat,
      view: state.view,
      legal: state.legal[seat],
      host: homeHost(),
    });
    const move = decided.move as Record<string, unknown> | undefined;
    if (move && Object.keys(move).length) await send({ op: 'act', seat, ...move });
  } catch {
    // Her Core is away; the next poll asks again.
  } finally {
    deciding = false;
  }
}

// ---- drawing the state ---------------------------------------------------------------

function show(state: TableState): void {
  const before = current;
  current = state;
  if (state.error) status.textContent = state.error;
  layoutFigures(state.seats);
  drawLabels(state);
  drawTable(state, before);
  drawHand(state);
  drawLobby(state);
  react(before, state);
  if (guest && aiko.table?.companion && aiko.home) {
    const seat = state.mine.find((s) => s.endsWith(':companion')) ?? '';
    const news = homeNews(before, state, seat);
    if (news) void aiko.home({ ...news, host: homeHost() }).catch(() => undefined);
    void playCompanion(state);
  }
}

function playerView(state: TableState, seat: string): Record<string, any> | undefined {
  return (state.view.players as Record<string, any>[] | undefined)?.find((p) => p.seat === seat);
}

function drawLabels(state: TableState): void {
  for (const seat of state.seats) {
    const figure = figures.get(seat.id);
    if (!figure) continue;
    const p = playerView(state, seat.id);
    const waiting = state.waiting.includes(seat.id);
    let extra = '';
    if (p && GAME === 'poker') extra = `${p.stack}${p.bet ? ` · ${p.bet}` : ''}${p.folded ? ' · ✕' : ''}`;
    if (p && GAME === 'durak') extra = `${p.count} 🂠${p.out ? ' ✓' : ''}`;
    const me = seat.id === state.me ? ` (${text('you')})` : '';
    figure.label.innerHTML = '';
    const name = document.createElement('strong');
    name.textContent = seat.name + me;
    const info = document.createElement('span');
    info.textContent = extra;
    figure.label.append(name, info);
    figure.label.classList.toggle('waiting', waiting);
  }
}

function drawTable(state: TableState, before: TableState | null): void {
  dynamic.clear();
  next = new Map();
  const v = state.view;
  const order = aroundMe(state.seats, state.me);
  const angles = seatAngles(order.length);
  if (state.playing || v.street === 'showdown' || v.over) {
    // Each seat's cards in front of it: face down unless shown.
    order.forEach((seat, i) => {
      if (seat.id === state.me) return;
      const p = playerView(state, seat.id);
      if (!p) return;
      const spot = seatSpot(angles[i], 0.72);
      const cards: string[] = GAME === 'poker' ? p.cards : Array(Math.min(p.count, 8)).fill('??');
      cards.forEach((card, k) => {
        const at = spot.clone().add(new THREE.Vector3((k - (cards.length - 1) / 2) * 0.16, 0, 0));
        put(`${seat.id}:${k}`, card, at, -angles[i], k * 0.002);
      });
    });
  }
  if (GAME === 'poker' && v.board) {
    (v.board as string[]).forEach((card, k) => put(`board:${k}`, card, new THREE.Vector3((k - 2) * (CARD_W + 0.06), 0, -0.1)));
    if (v.pot) chips(v.pot, new THREE.Vector3(0, 0, 0.42));
  }
  if (GAME === 'durak' && v.table) {
    (v.table as { attack: string; defend: string }[]).forEach((pair, k) => {
      const at = new THREE.Vector3((k - ((v.table.length as number) - 1) / 2) * (CARD_W + 0.12), 0, 0);
      put(`att:${pair.attack}`, pair.attack, at);
      if (pair.defend) put(`def:${pair.defend}`, pair.defend, at.clone().add(new THREE.Vector3(0.07, 0, 0.1)), 0.18, 0.004);
    });
    if (v.deck) {
      for (let i = 0; i < Math.min(6, Math.ceil(v.deck / 6)); i++) {
        const back = cardMesh('??');
        back.position.copy(DECK_AT).setY(0.075 + i * 0.006);
        back.rotation.z = Math.PI / 2;
        dynamic.add(back);
      }
      if (v.trump_card) {
        const trump = cardMesh(v.trump_card);
        trump.position.copy(DECK_AT).add(new THREE.Vector3(0.22, 0.06, 0));
        dynamic.add(trump);
      }
    }
  }
  if (soundOn && before && before.version !== state.version) sounds.play('place', 0.6, 0.25);
  placed = next;
}

function drawHand(state: TableState): void {
  handBox.innerHTML = '';
  actions.innerHTML = '';
  const me = playerView(state, state.me);
  const legal = state.legal[state.me] ?? {};
  const turn = myTurn(state);
  if (me) {
    const cards: string[] = GAME === 'poker' ? me.cards : me.cards;
    for (const card of cards) {
      const move = GAME === 'durak' && turn ? durakCardMove(legal, card) : null;
      handBox.appendChild(
        cardButton(card, !!move, () => {
          if (move) void send({ op: 'act', seat: state.me, action: move.action, card, target: move.amount ?? -1 });
        })
      );
    }
  }
  if (GAME === 'poker' && state.view.street === 'showdown' && !state.view.winner && state.mine.length) {
    actions.appendChild(button(text('Next hand'), () => void send({ op: 'deal' })));
  }
  if (turn) {
    const buttons = GAME === 'poker' ? pokerButtons(legal) : durakButtons(legal, !!state.view.taking);
    for (const b of buttons) {
      actions.appendChild(
        button(text(b.label, { n: b.amount ?? '' }), () => void send({ op: 'act', seat: state.me, action: b.action, amount: b.amount }))
      );
    }
  }
  status.textContent = statusLine(state);
}

function statusLine(state: TableState): string {
  const names = Object.fromEntries(state.seats.map((s) => [s.id, s.id === state.me ? text('you') : s.name]));
  const v = state.view;
  if (GAME === 'poker' && v.winner) {
    return v.winner === state.me ? text('You won the game') : text('{name} won the game', { name: names[v.winner] ?? '' });
  }
  if (GAME === 'durak' && v.over) {
    return v.durak === state.me ? text('You are the durak') : text('{name} is the durak', { name: names[v.durak] ?? '' });
  }
  if (GAME === 'poker' && v.street === 'showdown') {
    return Object.entries((v.result?.won ?? {}) as Record<string, number>)
      .map(([seat, n]) => (seat === state.me ? text('You won {n}', { n }) : text('{name} won {n}', { name: names[seat] ?? seat, n })))
      .join(' · ');
  }
  if (!state.playing) return text('Waiting for players');
  if (myTurn(state)) {
    if (GAME === 'durak') return text(state.legal[state.me]?.defend ? 'Tap a card to beat' : 'Tap a card to attack');
    return text('Your move');
  }
  const waiting = state.waiting.map((s) => names[s]).filter(Boolean).join(', ');
  const pot = GAME === 'poker' ? ` · ${text('Pot {n}', { n: v.pot ?? 0 })}` : ` · ${text('Trump')} ${cardFace('x' + (v.trump ?? 's')).suit}`;
  return text('{name} is thinking…', { name: waiting }) + pot;
}

function drawLobby(state: TableState): void {
  const seated = state.seats.some((s) => s.id === state.me);
  lobby.hidden = state.playing;
  if (state.playing) return;
  const form = lobby.querySelector<HTMLDivElement>('#lobby-form')!;
  const start = lobby.querySelector<HTMLButtonElement>('#start')!;
  const up = lobby.querySelector<HTMLButtonElement>('#up')!;
  form.hidden = seated;
  start.hidden = !seated;
  up.hidden = !seated;
  start.disabled = state.seats.length < 2;
  start.title = state.seats.length < 2 ? text('Two players at least') : '';
  start.textContent = text(state.view.street || state.view.over ? 'New game' : 'Start');
}

function react(before: TableState | null, state: TableState): void {
  const v = state.view;
  if (GAME === 'poker' && v.street === 'showdown' && (before?.view.street !== 'showdown' || before?.view.hand !== v.hand)) {
    const won = (v.result?.won ?? {}) as Record<string, number>;
    for (const [id, figure] of figures) figure.player.react(won[id] ? 'cheer' : 'hop');
    if (soundOn) sounds.play(won[state.me] ? 'win' : 'lose', 0.7, 1);
  }
  if (GAME === 'durak' && v.over && !before?.view.over) {
    for (const [id, figure] of figures) figure.player.react(id === v.durak ? 'sad' : 'cheer');
    if (soundOn) sounds.play(v.durak === state.me ? 'lose' : 'win', 0.7, 1);
  }
}

// ---- lobby -----------------------------------------------------------------------------

document.querySelector<HTMLInputElement>('#name')!.value = localStorage.getItem('aiko.cards.name') ?? '';
document.querySelector<HTMLInputElement>('#name')!.placeholder = text('Your name');
document.querySelector<HTMLSpanElement>('#with-her-label')!.textContent = text('With my companion');
const withHer = document.querySelector<HTMLLabelElement>('#with-her-row')!;
// At a friend's table the person brings a companion only if they chose to in the app.
withHer.hidden = guest && !aiko.table?.companion;
document.querySelector<HTMLInputElement>('#with-her')!.checked = !guest || !!aiko.table?.companion;
const sitButton = document.querySelector<HTMLButtonElement>('#sit')!;
sitButton.textContent = text('Sit down');
sitButton.addEventListener('click', () => void sit());
document.querySelector<HTMLButtonElement>('#start')!.addEventListener('click', () => void send({ op: 'start' }));
const upButton = document.querySelector<HTMLButtonElement>('#up')!;
upButton.textContent = text('Get up');
upButton.addEventListener('click', () => void send({ op: 'leave' }));
document.querySelector<HTMLSpanElement>('#chips-note')!.textContent = GAME === 'poker' ? text('Play chips only') : '';
document.title = text(GAME === 'poker' ? 'Poker' : 'Durak');

// ---- the loop ------------------------------------------------------------------------

const clock = new THREE.Clock();
const projected = new THREE.Vector3();

function frame(): void {
  const dt = Math.min(0.05, clock.getDelta());
  for (let i = flights.length - 1; i >= 0; i--) {
    const f = flights[i];
    f.t += (dt * 1000) / FLY_MS;
    const k = Math.min(1, f.t);
    const ease = 1 - Math.pow(1 - k, 3);
    f.mesh.position.lerpVectors(f.from, f.to, ease);
    f.mesh.position.y += Math.sin(k * Math.PI) * 0.25;
    if (k >= 1) flights.splice(i, 1);
  }
  for (const figure of figures.values()) {
    figure.player.update(dt, 0, 0, 0);
    projected.copy(figure.at).setY(1.05).project(camera);
    // Far seats sit near the top edge: keep their names on screen, under the status line.
    const x = ((projected.x + 1) / 2) * window.innerWidth;
    const y = ((1 - projected.y) / 2) * window.innerHeight;
    figure.label.style.left = `${Math.min(window.innerWidth - 70, Math.max(70, x))}px`;
    figure.label.style.top = `${Math.max(LABEL_TOP, y)}px`;
  }
  renderer.render(scene, camera);
  requestAnimationFrame(frame);
}

async function poll(): Promise<void> {
  if (!busy) {
    try {
      const state = (await aiko.call({ op: 'state' })) as unknown as TableState;
      if (!current || state.version !== current.version || state.waiting.join() !== current.waiting.join()) show(state);
      else if (guest) void playCompanion(state);
    } catch {
      // Core is away for a moment; the next poll tries again.
    }
  }
  setTimeout(() => void poll(), POLL_MS);
}

document.querySelector('#boot')?.remove();
requestAnimationFrame(frame);
void poll();
