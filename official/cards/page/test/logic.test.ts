// The card table's screen rules: seats around the person, buttons for each
// legal move, the friend's companion's turn and the news she hears at home.
// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  BoutKeeper,
  HOLD_MS,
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

// ---- the bout that has just ended (CD18) ----------------------------------------------
// Owner, 2026-12-28: the second card thrown in was beaten and everything was
// swept off in the same second, so nobody could see what had beaten it.

const PAIRS = [
  { attack: '7c', defend: '8c' },
  { attack: '7s', defend: '8s' },
];

function durak(view: Record<string, any> = {}, over: Partial<TableState> = {}): TableState {
  return state({
    game: 'durak',
    me: 'owner',
    mine: ['owner'],
    seats: [seat('owner'), seat('her', 'companion')],
    waiting: ['owner'],
    legal: { owner: { attack: ['Kd'] } },
    view: {
      table: [],
      taking: false,
      over: false,
      durak: '',
      last_bout: null,
      players: [
        { seat: 'owner', count: 1, cards: ['Kd'] },
        { seat: 'her', count: 5, cards: [] },
      ],
      ...view,
    },
    ...over,
  });
}

/** A `BoutKeeper` with a clock of its own: what it painted, and `pass(ms)`. */
function keeper() {
  let now = 0;
  let due: { at: number; run: () => void } | null = null;
  const painted: TableState[] = [];
  const keep = new BoutKeeper((s) => painted.push(s), {
    now: () => now,
    wait: (run, ms) => {
      due = { at: now + ms, run };
    },
  });
  const pass = (ms: number) => {
    now += ms;
    if (due && now >= due.at) {
      const run = due.run;
      due = null;
      run();
    }
  };
  return { keep, painted, pass, last: () => painted[painted.length - 1] };
}

test('the last beat stays on the table before it is swept off', () => {
  const k = keeper();
  k.keep.show(durak({ table: [PAIRS[0], { attack: '7s', defend: '' }] }));
  // Her beat ended the bout, and she has already attacked: one poll brings both.
  k.keep.show(durak({ table: [{ attack: '6d', defend: '' }], last_bout: { n: 1, by: 'her', how: 'beaten', table: PAIRS } }));
  assert.deepEqual(k.last().view.table, PAIRS);
  assert.equal(k.last().view.ended, 'beaten');
  assert.deepEqual(k.last().legal, {}); // no tap on a table that is no longer there
  assert.equal(k.keep.held, true);
  k.pass(HOLD_MS - 1);
  assert.deepEqual(k.last().view.table, PAIRS);
  k.pass(1);
  assert.deepEqual(k.last().view.table, [{ attack: '6d', defend: '' }]);
  assert.equal(k.keep.held, false);
  assert.ok(HOLD_MS >= 2000);
});

test('what came during the hold is shown after it, and a second bout is held too', () => {
  const k = keeper();
  k.keep.show(durak());
  k.keep.show(durak({ last_bout: { n: 1, by: 'her', how: 'beaten', table: PAIRS } }));
  const next = [{ attack: '9d', defend: 'Td' }];
  k.keep.show(durak({ last_bout: { n: 2, by: 'owner', how: 'beaten', table: next } }));
  assert.deepEqual(k.last().view.table, PAIRS);
  k.pass(HOLD_MS);
  assert.deepEqual(k.last().view.table, next);
  k.pass(HOLD_MS);
  assert.deepEqual(k.last().view.table, []);
});

test('a table everyone has already looked at is not held again', () => {
  const k = keeper();
  k.keep.show(durak({ table: PAIRS }));
  k.pass(HOLD_MS);
  k.keep.show(durak({ last_bout: { n: 1, by: 'her', how: 'beaten', table: PAIRS } })); // «Beaten» pressed
  assert.deepEqual(k.last().view.table, []);
});

test('taken cards are seen on the table first, and not twice in the hand', () => {
  const k = keeper();
  k.keep.show(durak({ table: [{ attack: '7s', defend: '' }] }));
  k.pass(HOLD_MS);
  const players = [
    { seat: 'owner', count: 2, cards: ['7s', 'Kd'] },
    { seat: 'her', count: 6, cards: [] },
  ];
  k.keep.show(durak({ players, last_bout: { n: 1, by: 'owner', how: 'taken', table: [{ attack: '7s', defend: '' }] } }));
  assert.equal(k.last().view.ended, 'taken');
  assert.equal(k.last().view.taker, 'owner');
  assert.deepEqual(k.last().view.players[0], { seat: 'owner', count: 1, cards: ['Kd'] });
  k.pass(HOLD_MS);
  assert.deepEqual(k.last().view.players[0].cards, ['7s', 'Kd']);
});

test('the last bout of a game is seen before the durak is named', () => {
  const k = keeper();
  k.keep.show(durak());
  k.keep.show(durak({ over: true, durak: 'owner', last_bout: { n: 9, by: 'her', how: 'beaten', table: PAIRS } }, { playing: false }));
  assert.equal(k.last().view.over, false);
  assert.equal(k.last().playing, true);
  k.pass(HOLD_MS);
  assert.equal(k.last().view.over, true);
});

test('opening the page mid-game, a new game and an older plugin hold nothing', () => {
  const k = keeper();
  k.keep.show(durak({ last_bout: { n: 4, by: 'her', how: 'beaten', table: PAIRS } }));
  assert.equal(k.keep.held, false);
  k.keep.show(durak({ last_bout: null }));
  k.keep.show(durak({ last_bout: undefined }));
  assert.equal(k.keep.held, false);
  assert.equal(k.painted.length, 3);
});

test('the same table drawn again (2D / 3D) keeps the hold', () => {
  const k = keeper();
  k.keep.show(durak());
  k.keep.show(durak({ last_bout: { n: 1, by: 'her', how: 'beaten', table: PAIRS } }));
  k.keep.again();
  assert.deepEqual(k.last().view.table, PAIRS);
  assert.equal(k.painted.length, 3);
});
