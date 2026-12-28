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
 *
 * «2D / 3D» (roadmap 6.5.7): a phone held upright starts on the flat view,
 * the middle of the table from above with cards as big as the hand's; a
 * tablet and a PC start in 3D. The seat tags and the «who is winning» bar
 * (poker: chips; durak: cards in hand) stand under the hint, never on the table.
 */

import * as THREE from 'three';

import { Player } from '../../chess/page/player';
import { Sounds } from '../../chess/page/sounds';
import { everyFrame } from '../../chess/page/loop';
import { keep, recall } from '../../_table/store.ts';
import { TableClient, type Aiko } from '../../_table/client.ts';
import { figureFor } from '../../_table/figures.ts';
import { chosenView, drawLead, drawViewButton, switchView, type ViewMode } from '../../_table/view.ts';
import {
  BoutKeeper,
  aroundMe,
  cardFace,
  durakButtons,
  durakCardMove,
  homeNews,
  myTurn,
  pokerButtons,
  cameraPose,
  seatAngles,
  standingNumbers,
  tableZoom,
} from './logic';
import type { Seat, TableState } from './logic';
import { text } from './words';
import { seatName } from '../../_table/seats.ts';

declare global {
  interface Window {
    aiko: Aiko;
  }
}

const GAME = (document.body.dataset.game === 'durak' ? 'durak' : 'poker') as 'poker' | 'durak';
const FLY_MS = 380;
const aiko = window.aiko;
const sounds = new Sounds();
const client = new TableClient(aiko, { key: 'cards', text, show: (state) => bouts.show(state), news: homeNews });
let mode: ViewMode = chosenView(GAME, window.innerWidth, window.innerHeight);
document.body.dataset.view = mode;
/** What the page shows: the client's state, but a bout that has just ended first. */
let shown: TableState | null = null;
const bouts = new BoutKeeper((state) => {
  // The lobby's «New game» waits for the last bout too.
  document.body.classList.toggle('bout-ended', !!state.view.ended);
  show(state, shown);
  shown = state;
});
const send = (request: Record<string, unknown>) => client.send(request);
let soundOn = recall('aiko.cards.sound') !== 'off';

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
  // A narrow phone screen needs the camera further back to see the whole oval;
  // 7.6 fit a tablet held upright (0.62), a phone (0.45) cut the deck off (N6).
  const pose = cameraPose(camera.aspect);
  camera.position.set(...pose.at);
  camera.lookAt(...pose.look);
  camera.updateProjectionMatrix();
  placePanels();
}
window.addEventListener('resize', resize);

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
  at: THREE.Vector3;
}
const figures = new Map<string, Figure>();

function seatSpot(angle: number, scale = 1.18): THREE.Vector3 {
  // Angle 0 is the near side, where the person stands.
  return new THREE.Vector3(Math.sin(angle) * RX * scale, 0, Math.cos(angle) * RZ * scale);
}

function layoutFigures(seats: Seat[]): void {
  const order = aroundMe(seats, client.current?.me ?? '');
  const angles = seatAngles(order.length);
  const ids = new Set(order.map((s) => s.id));
  for (const [id, figure] of figures) {
    if (!ids.has(id)) {
      scene.remove(figure.player.root);
      figures.delete(id);
    }
  }
  order.forEach((seat, i) => {
    let figure = figures.get(seat.id);
    if (!figure) {
      const player = figureFor(seat, aiko);
      player.root.scale.setScalar(0.75);
      scene.add(player.root);
      figure = { player, at: new THREE.Vector3() };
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
const soundButton = document.querySelector<HTMLButtonElement>('[data-sound]')!;

function showSound(): void {
  soundButton.textContent = text(soundOn ? 'Sound: on' : 'Sound: off');
  soundButton.setAttribute('aria-pressed', String(soundOn));
}
soundButton.addEventListener('click', () => {
  soundOn = !soundOn;
  keep('aiko.cards.sound', soundOn ? 'on' : 'off');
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

// ---- drawing the state ---------------------------------------------------------------

function show(state: TableState, before: TableState | null): void {
  layoutFigures(state.seats);
  drawTags(state);
  drawStanding(state);
  drawTable(state, before);
  drawHand(state);
  drawFlat(state);
  react(before, state);
}

function playerView(state: TableState, seat: string): Record<string, any> | undefined {
  return (state.view.players as Record<string, any>[] | undefined)?.find((p) => p.seat === seat);
}

// ---- seat tags and the «who is winning» bar, under the hint ---------------------------

const standingBox = document.querySelector<HTMLDivElement>('#standing')!;
const leadBar = document.querySelector<HTMLDivElement>('#lead')!;
const tagsMine = document.querySelector<HTMLDivElement>('#tags-mine')!;
const tagsTheirs = document.querySelector<HTMLDivElement>('#tags-theirs')!;

/** Each seat's tag (name; chips and bet, or cards held), yours left and the others right, under the hint: never on the table. */
function drawTags(state: TableState): void {
  tagsMine.innerHTML = '';
  tagsTheirs.innerHTML = '';
  for (const seat of aroundMe(state.seats, state.me)) {
    const p = playerView(state, seat.id);
    let extra = '';
    if (p && GAME === 'poker') extra = `${p.stack}${p.bet ? ` · ${p.bet}` : ''}${p.folded ? ' · ✕' : ''}`;
    if (p && GAME === 'durak') extra = `${p.count} 🂠${p.out ? ' ✓' : ''}`;
    const tag = document.createElement('div');
    tag.className = 'seat';
    const name = document.createElement('strong');
    name.textContent = seatName(seat, text) + (seat.id === state.me ? ` (${text('you')})` : '');
    const info = document.createElement('span');
    info.textContent = extra;
    tag.append(name, info);
    tag.classList.toggle('waiting', state.waiting.includes(seat.id));
    (seat.id === state.me || state.mine.includes(seat.id) ? tagsMine : tagsTheirs).append(tag);
  }
}

/** The bar: your chips and the most any other has (poker), or your cards and the fewest any other holds (durak). */
function drawStanding(state: TableState): void {
  const numbers = standingNumbers(state, GAME);
  leadBar.hidden = !numbers;
  if (numbers) {
    const label = GAME === 'poker' ? 'Chips: yours {mine}, the most of the others {theirs}' : 'Cards in hand: yours {mine}, the fewest of the others {theirs} (fewer is better)';
    drawLead(leadBar, numbers.mine, numbers.theirs, text(label, numbers), numbers.lowerWins);
  }
  standingBox.hidden = !state.seats.length;
  placePanels();
}

/** The bar and tags go just under the hint and the buttons; the flat table fills the rest, above your hand. */
function placePanels(): void {
  const hud = document.querySelector('.hud')!.getBoundingClientRect();
  const tools = document.querySelector('.tools')!.getBoundingClientRect();
  standingBox.style.top = `${Math.max(hud.bottom, tools.bottom) + 8}px`;
  const top = standingBox.hidden ? Math.max(hud.bottom, tools.bottom) : standingBox.getBoundingClientRect().bottom;
  const bottom = document.querySelector('.bottom')!.getBoundingClientRect();
  flat.style.top = `${top + 12}px`;
  flat.style.bottom = `${window.innerHeight - (bottom.height > 0 ? bottom.top : window.innerHeight - 12) + 12}px`;
}

// ---- the flat view ------------------------------------------------------------------

const flat = document.querySelector<HTMLDivElement>('#flat')!;

/** A card on the flat table, face up or its back. */
function flatCard(card: string): HTMLElement {
  const node = document.createElement('span');
  if (card === '??') {
    node.className = 'card back';
    return node;
  }
  const face = cardFace(card);
  node.className = `card${face.red ? ' red' : ''}`;
  node.innerHTML = `<b>${face.rank}</b><span>${face.suit}</span>`;
  return node;
}

/** The middle of the table from above: the board and the pot (poker), the pairs, the deck and the trump (durak). */
function drawFlat(state: TableState): void {
  flat.innerHTML = '';
  if (mode !== 'flat' || !state.seats.length) return;
  placePanels();
  const v = state.view;
  const felt = document.createElement('div');
  felt.className = 'felt';
  const laid = document.createElement('div');
  laid.className = 'laid';
  felt.append(laid);
  const row = (...cards: HTMLElement[]) => {
    const r = document.createElement('div');
    r.className = 'row';
    r.append(...cards);
    return r;
  };
  const note = (words: string) => {
    const n = document.createElement('span');
    n.className = 'note';
    n.textContent = words;
    return n;
  };
  if (GAME === 'poker') {
    if (v.board?.length) laid.append(row(...(v.board as string[]).map(flatCard)));
    if (v.pot) laid.append(note(text('Pot {n}', { n: v.pot })));
    // Cards the others show (the showdown), each under its owner's name.
    for (const seat of aroundMe(state.seats, state.me)) {
      const p = playerView(state, seat.id);
      if (seat.id === state.me || !p?.cards?.length || (p.cards as string[]).every((c) => c === '??')) continue;
      laid.append(note(seatName(seat, text)), row(...(p.cards as string[]).map(flatCard)));
    }
  } else {
    if (v.table?.length) {
      laid.append(
        row(
          ...(v.table as { attack: string; defend: string }[]).map((pair) => {
            const p = document.createElement('div');
            p.className = 'pair';
            p.append(flatCard(pair.attack));
            if (pair.defend) p.append(flatCard(pair.defend));
            return p;
          })
        )
      );
    }
    const bits: string[] = [];
    if (v.deck) bits.push(text('Deck: {n}', { n: v.deck }));
    if (v.trump) bits.push(`${text('Trump')} ${cardFace('x' + v.trump).suit}`);
    if (v.trump_card && v.deck) laid.append(row(flatCard(v.trump_card)));
    if (bits.length) laid.append(note(bits.join(' · ')));
  }
  flat.append(felt);
  fitTable();
}

/** Smaller cards rather than cards cut by the table's edge on a short phone (M446). */
function fitTable(): void {
  const laid = flat.querySelector<HTMLElement>('.laid');
  if (!laid) return;
  laid.style.zoom = '1';
  laid.style.zoom = String(tableZoom(laid.offsetHeight, flat.clientHeight));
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
      const at = new THREE.Vector3((k - ((v.table.length as number) - 1) / 2) * (CARD_W + 0.12), 0, 0.14);
      put(`att:${pair.attack}`, pair.attack, at);
      if (pair.defend) put(`def:${pair.defend}`, pair.defend, at.clone().add(new THREE.Vector3(0.05, 0, 0.25)), -0.07, 0.004);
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
  const names = Object.fromEntries(state.seats.map((s) => [s.id, s.id === state.me ? text('you') : seatName(s, text)]));
  const v = state.view;
  if (GAME === 'poker' && v.winner) {
    return v.winner === state.me ? text('You won the game') : text('{name} won the game', { name: names[v.winner] ?? '' });
  }
  if (v.ended === 'beaten') return text('Beaten: the cards leave the table');
  if (v.ended === 'taken') {
    return v.taker === state.me ? text('You take the cards') : text('{name} takes the cards', { name: names[v.taker] ?? '' });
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

// ---- the loop ------------------------------------------------------------------------

const clock = new THREE.Clock();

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
  // The flat view draws nothing here: the 3D table rests until it is shown again.
  if (mode !== '3d') return;
  for (const figure of figures.values()) figure.player.update(dt, 0, 0, 0);
  renderer.render(scene, camera);
}


document.querySelector('#boot')?.remove();

// ---- «2D / 3D» ------------------------------------------------------------------------

const viewButton = document.querySelector<HTMLButtonElement>('#view')!;
drawViewButton(viewButton, mode, text);
viewButton.addEventListener('click', () => {
  sounds.unlock();
  mode = switchView(GAME, mode);
  document.body.dataset.view = mode;
  drawViewButton(viewButton, mode, text);
  bouts.again();
});
resize();
if (typeof ResizeObserver !== 'undefined') {
  const watch = new ResizeObserver(() => {
    placePanels();
    fitTable();
  });
  watch.observe(document.querySelector('.hud')!);
  watch.observe(document.querySelector('.bottom')!);
}
document.querySelector<HTMLSpanElement>('#chips-note')!.textContent = GAME === 'poker' ? text('Play chips only') : '';
document.title = text(GAME === 'poker' ? 'Poker' : 'Durak');
// One frame that throws must not stop the table (aisuka M198).
everyFrame(frame);
client.run();
