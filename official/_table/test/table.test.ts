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

// The app speaks Spanish and Japanese too (aisuka M225); the game pages fell
// back to English there (regression 2026-12-19). Every word has all four.
test('every game page word is in Ukrainian, Russian, Spanish and Japanese', async () => {
  const { readFileSync, readdirSync, existsSync } = await import('node:fs');
  const root = new URL('../../', import.meta.url);
  const files = ['_table/words.ts', ...readdirSync(root).map((d) => `${d}/page/words.ts`).filter((f) => existsSync(new URL(f, root)))];
  assert.ok(files.length >= 8, files.join());
  for (const file of files) {
    const src = readFileSync(new URL(file, root), 'utf8');
    const count = (lang: string) => (src.match(new RegExp(`\\b${lang}: ['"]`, 'g')) ?? []).length;
    assert.ok(count('uk') > 0, file);
    for (const lang of ['ru', 'es', 'ja']) assert.equal(count(lang), count('uk'), `${file}: ${lang}`);
  }
  (globalThis as any).window = { aiko: { lang: 'ja' } };
  assert.equal(makeText({}).text('Your move'), 'あなたの番です');
  (globalThis as any).window.aiko.lang = 'es';
  assert.equal(makeText({}).text('{name} is thinking…', { name: 'Aiko' }), 'Aiko está pensando…');
});

test('the lobby shows the owner the score against her, draws after it (D188)', async () => {
  const { scoreLine } = await import('../seats.ts');
  (globalThis as any).window = { aiko: { lang: 'ru' } };
  const { text } = makeText({});
  const owner = (over: Partial<TableState>) => state({ me: 'owner', mine: ['owner'], playing: false, ...over });
  const her = { ...seat('her'), name: 'Jarvis' };
  assert.equal(scoreLine(owner({ seats: [seat('owner'), her], score: { owner: 3, her: 2, draws: 0 } }), text), 'Вы 3 : 2 Джарвис');
  assert.equal(scoreLine(owner({ seats: [seat('owner')], score: { owner: 1, her: 4, draws: 2 } }), text), 'Счёт 1 : 4 · ничьих: 2');
  // No games yet, an older Core, a guest's page: no line.
  assert.equal(scoreLine(owner({ score: { owner: 0, her: 0, draws: 0 } }), text), '');
  assert.equal(scoreLine(owner({ score: null }), text), '');
  assert.equal(scoreLine(state({ score: { owner: 3, her: 2, draws: 0 } }), text), '');
});
