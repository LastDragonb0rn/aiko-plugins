// The card table's screen rules: seats around the person, buttons for each
// legal move, the friend's companion's turn and the news she hears at home.
// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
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
  standingNumbers,
  tableZoom,
  type Seat,
  type TableState,
} from '../logic.ts';

const seat = (id: string, kind: Seat['kind'] = 'person'): Seat => ({ id, name: id, kind, by: id, body: true, gender: '' });

function state(over: Partial<TableState> = {}): TableState {
  return {
    game: 'poker',
    version: 1,
    me: 'guest:1',
    mine: ['guest:1', 'guest:1:companion'],
    seats: [seat('owner'), seat('her', 'companion'), seat('guest:1'), seat('guest:1:companion', 'companion')],
    playing: true,
    view: {},
    waiting: [],
    legal: {},
    ...over,
  };
}

test('the person always sits nearest, the others follow in play order', () => {
  const order = aroundMe(state().seats, 'guest:1').map((s) => s.id);
  assert.deepEqual(order, ['guest:1', 'guest:1:companion', 'owner', 'her']);
  assert.deepEqual(aroundMe(state().seats, 'nobody').map((s) => s.id)[0], 'owner');
  const angles = seatAngles(4);
  assert.equal(angles[0], 0);
  assert.ok(Math.abs(angles[2] - Math.PI) < 1e-9);
});

test('the friend\'s page plays its companion only when the game waits on her', () => {
  const legal = { 'guest:1:companion': { fold: true } };
  assert.equal(companionToMove(state({ waiting: ['guest:1:companion'], legal })), 'guest:1:companion');
  assert.equal(companionToMove(state({ waiting: ['her'], legal })), '');
  assert.equal(companionToMove(state({ waiting: ['guest:1:companion'], legal, playing: false })), '');
  assert.equal(myTurn(state({ waiting: ['guest:1'], legal: { 'guest:1': { check: true } } })), 'guest:1');
  assert.equal(myTurn(state({ waiting: ['owner'], legal: {} })), '');
});

test('poker buttons follow what the engine allows', () => {
  const b = pokerButtons({ fold: true, call: 20, raise: [40, 1000] });
  assert.deepEqual(b.map((x) => [x.action, x.amount]), [['fold', undefined], ['call', 20], ['raise', 40], ['raise', 1000]]);
  assert.deepEqual(pokerButtons({ check: true, raise: [500, 500] }).map((x) => x.label), ['Check', 'Raise to {n}']);
});

test('durak: cards that attack or beat, and take / beaten / done', () => {
  const legal = { attack: ['6s'], defend: { '0': ['Qd'], '1': ['As'] }, take: true, pass: true };
  assert.deepEqual(durakCardMove(legal, '6s'), { action: 'attack', label: '', card: '6s' });
  assert.deepEqual(durakCardMove(legal, 'As'), { action: 'defend', label: '', card: 'As', amount: 1 });
  assert.equal(durakCardMove(legal, '7h'), null);
  assert.deepEqual(durakButtons(legal, false).map((x) => x.label), ['Take', 'Beaten']);
  assert.deepEqual(durakButtons({ pass: true }, true).map((x) => x.label), ['Done']);
});

test('card faces', () => {
  assert.deepEqual(cardFace('Th'), { rank: '10', suit: '♥', red: true });
  assert.deepEqual(cardFace('As'), { rank: 'A', suit: '♠', red: false });
});

test('her news at home: once per finished hand or game, never mid-hand', () => {
  const before = state({ view: { street: 'river', hand: 3 } });
  const after = state({ view: { street: 'showdown', hand: 3, result: { won: { 'guest:1:companion': 60 } } } });
  assert.deepEqual(homeNews(before, after, 'guest:1:companion'), { op: 'news', event: 'hand', won: 60 });
  assert.equal(homeNews(after, after, 'guest:1:companion'), null);
  assert.equal(homeNews(before, before, 'guest:1:companion'), null);
  const d0 = state({ game: 'durak', view: { over: false } });
  const d1 = state({ game: 'durak', view: { over: true, durak: 'owner' } });
  assert.deepEqual(homeNews(d0, d1, 'guest:1:companion'), { op: 'news', event: 'game', outcome: 'owner is the durak' });
  assert.equal(homeNews(d0, d1, ''), null);
});

test('the «who is winning» bar: poker chips, the most of the others; durak cards, the fewest (6.5.7)', () => {
  const base = { game: 'poker', version: 1, me: 'a', mine: ['a'], seats: [], playing: true, waiting: [], legal: {} } as unknown as TableState;
  const poker = { ...base, view: { players: [{ seat: 'a', stack: 500 }, { seat: 'b', stack: 640 }, { seat: 'c', stack: 260 }] } } as TableState;
  assert.deepEqual(standingNumbers(poker, 'poker'), { mine: 500, theirs: 640, lowerWins: false });
  const durak = { ...base, view: { players: [{ seat: 'a', count: 6, cards: ['6s'] }, { seat: 'b', count: 4 }, { seat: 'c', count: 0, out: true }] } } as TableState;
  assert.deepEqual(standingNumbers(durak, 'durak'), { mine: 6, theirs: 0, lowerWins: true });
  assert.equal(standingNumbers({ ...base, view: { players: [{ seat: 'a', stack: 1 }] } } as TableState, 'poker'), null);
});

test('what lies on the flat table shrinks to fit a short phone (M446)', () => {
  assert.equal(tableZoom(150, 300), 1);
  assert.ok(300 * tableZoom(300, 218) <= 218 - 24);
  assert.equal(tableZoom(3000, 218), 0.45);
});
