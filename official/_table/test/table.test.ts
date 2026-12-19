// Shared table page code: seats around the person, whose move it is, the
// companion this page plays at a friend's table, and the lobby's words.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { aroundMe, companionToMove, myCompanion, myTurn, seatAngles, seatName, type Seat, type TableState } from '../seats.ts';
import { LOBBY, makeText } from '../words.ts';

const seat = (id: string): Seat => ({ id, name: id, kind: id.endsWith('companion') || id === 'her' ? 'companion' : 'person', by: id, body: true, gender: '' });
const state = (over: Partial<TableState>): TableState => ({
  game: 'g',
  version: 1,
  me: 'guest:1',
  mine: ['guest:1', 'guest:1:companion'],
  seats: ['owner', 'her', 'guest:1', 'guest:1:companion'].map(seat),
  playing: true,
  view: {},
  waiting: [],
  legal: {},
  ...over,
});

test('seats turn around the person', () => {
  assert.deepEqual(aroundMe(state({}).seats, 'guest:1').map((s) => s.id), ['guest:1', 'guest:1:companion', 'owner', 'her']);
  assert.equal(seatAngles(2)[1], Math.PI);
});

test('whose move, and the companion this page plays', () => {
  assert.equal(myTurn(state({ waiting: ['guest:1'], legal: { 'guest:1': { x: 1 } } })), 'guest:1');
  assert.equal(myTurn(state({ waiting: ['guest:1'], legal: {} })), '');
  assert.equal(companionToMove(state({ waiting: ['guest:1:companion'], legal: { 'guest:1:companion': { x: 1 } } })), 'guest:1:companion');
  assert.equal(companionToMove(state({ waiting: ['her'], legal: { her: { x: 1 } } })), '');
  assert.equal(myCompanion(state({})), 'guest:1:companion');
});

test('the lobby speaks three languages and a page adds its own words', () => {
  (globalThis as any).window = { aiko: { lang: 'uk' } };
  const { text, keys } = makeText({ Hello: { uk: 'Привіт', ru: 'Привет' } });
  assert.equal(text('Hello'), 'Привіт');
  assert.equal(text('{name} is thinking…', { name: 'Паша' }), 'Паша думає…');
  // Bug (tablet run 2026-12-19): «Host (ви)» in the Ukrainian UI; her own name stays hers.
  const host = { id: 'owner', name: 'Host', kind: 'person', by: 'owner', body: true, gender: '' } as const;
  assert.equal(seatName(host, text), 'Господар');
  assert.equal(seatName({ ...host, name: 'Nazar' }, text), 'Nazar');
  // N4 (regression 2026-12-19): the app says «Джарвіс», so the seat does too; other names stay.
  assert.equal(seatName({ ...host, id: 'her', kind: 'companion', name: 'Jarvis' }, text), 'Джарвіс');
  assert.equal(seatName({ ...host, id: 'her', kind: 'companion', name: 'Aiko' }, text), 'Айко');
  assert.equal(seatName({ ...host, id: 'guest:1:companion', kind: 'companion', name: 'Lumi' }, text), 'Lumi');
  // Bug (tablet run 2026-12-19): under Jarvis «за неї» was the wrong gender; the note names no one.
  assert.equal(text('The engine made this move'), 'Цей хід зробив рушій');
  for (const key of Object.keys(LOBBY)) assert.ok(keys.includes(key));
  (globalThis as any).window.aiko.lang = 'en';
  assert.equal(text('Hello'), 'Hello');
});
