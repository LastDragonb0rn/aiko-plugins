// Bug (aisuka M198, then the table games): chess and checkers froze when one
// frame threw (the loop asked for the next frame at its end) or a promise the
// board waited on never settled. The table pages had the same loop, and the
// table client waits on every call before it takes another tap or polls
// again. Run: npm test (from any table page).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { TableClient, type Aiko } from '../client.ts';

const PAGES = ['backgammon', 'battleship', 'cards', 'dominoes', 'reversi'];
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));
const never = () => new Promise<Record<string, unknown>>(() => undefined);

test('every table page keeps its frame loop after a frame that throws', () => {
  for (const page of PAGES) {
    const main = readFileSync(new URL(`../../${page}/page/main.ts`, import.meta.url), 'utf8');
    assert.match(main, /everyFrame\(/, page);
    assert.doesNotMatch(main, /requestAnimationFrame\(/, `${page}: the loop goes through everyFrame`);
  }
});

/** Just enough of a page for the client: every element is a plain object. */
function fakePage(): Record<string, any> {
  const elements: Record<string, any> = {};
  (globalThis as any).document = {
    querySelector: (selector: string) =>
      (elements[selector] ??= { textContent: '', hidden: false, disabled: false, title: '', value: '', checked: false, addEventListener: () => undefined }),
  };
  (globalThis as any).localStorage = { getItem: () => null, setItem: () => undefined };
  return elements;
}

const state = { game: 'g', version: 1, me: 'owner', mine: ['owner'], seats: [], playing: true, view: {}, waiting: [], legal: {} };

test('a call that never answers does not hold the table: the next tap is sent', async () => {
  fakePage();
  let calls = 0;
  const aiko: Aiko = { lang: 'en', call: () => (++calls === 1 ? never() : Promise.resolve({ ...state })) };
  const client = new TableClient(aiko, { key: 't', text: (k) => k, show: () => undefined, callLimitMs: 30 });
  await client.send({ op: 'act' });
  await client.send({ op: 'act' });
  assert.equal(calls, 2, 'the second tap reached the table');
  assert.equal(client.current?.version, 1);
});

test('the poll goes on after a call that never answers', async () => {
  fakePage();
  let calls = 0;
  const aiko: Aiko = { lang: 'en', call: () => (++calls === 1 ? never() : Promise.resolve({ ...state })) };
  const client = new TableClient(aiko, { key: 't', text: (k) => k, show: () => undefined, callLimitMs: 20, pollMs: 5 });
  client.run();
  await wait(120);
  client.stop();
  assert.ok(calls >= 3, `polled ${calls} times`);
});

// Regression 2026-12-19 (N1): «Just the two of us» opened backgammon and
// Battleship on the seat lobby (name, «With my companion», «Sit down»). The
// person came to play with her: the page seats them both and starts.
test('«Just the two of us»: seated with her and started once, never at a friend\'s table', async () => {
  const asked: Record<string, unknown>[] = [];
  const lobby = { ...state, playing: false, seats: [] as any[] };
  const run = async (table: Aiko['table'], answers: (r: Record<string, unknown>) => any) => {
    fakePage();
    asked.length = 0;
    const aiko: Aiko = { lang: 'en', table, call: async (r) => (asked.push(r), answers(r)) };
    const client = new TableClient(aiko, { key: 't', text: (k) => k, show: () => undefined, pollMs: 5 });
    client.run();
    await wait(80);
    client.stop();
  };
  const owner = { id: 'owner', name: '', kind: 'person', by: 'owner', body: true, gender: '' };
  const her = { ...owner, id: 'her', kind: 'companion' };
  let sat = false;
  let started = false;
  await run({ guest: false, companion: false, alone: true }, (r) => {
    if (r.op === 'sit') sat = true;
    if (r.op === 'start') started = true;
    return { ...lobby, version: sat ? 2 : 1, seats: sat ? [owner, her] : [], playing: started };
  });
  assert.deepEqual(asked.filter((r) => r.op !== 'state').map((r) => r.op), ['sit', 'start']);
  assert.equal(asked.find((r) => r.op === 'sit')?.companion, true);
  // A game that ended stays on «New game»: no second start by itself.
  started = false;
  assert.equal(asked.filter((r) => r.op === 'start').length, 1);
  await run({ guest: false, companion: false }, () => lobby);
  assert.deepEqual(asked.filter((r) => r.op !== 'state'), [], 'no seat taken without «Just the two of us»');
  await run({ guest: true, companion: true, alone: true }, () => lobby);
  assert.deepEqual(asked.filter((r) => r.op !== 'state'), [], 'never at a friend\'s table');
});

// Night run 2026-12-21 batch 5 (M331): after the game was updated from the
// store the table was empty, and the page showed «Waiting for players / Your
// name / Sit down» instead of the game with her.
test('«Just the two of us» seats them again when the table forgot them', async () => {
  fakePage();
  const asked: Record<string, unknown>[] = [];
  const owner = { id: 'owner', name: '', kind: 'person', by: 'owner', body: true, gender: '' };
  const her = { ...owner, id: 'her', kind: 'companion' };
  let seats: any[] = [];
  let playing = false;
  let version = 1;
  const aiko: Aiko = {
    lang: 'en',
    table: { guest: false, companion: false, alone: true },
    call: async (r) => {
      asked.push(r);
      if (r.op === 'sit') (seats = [owner, her]), (version += 1);
      if (r.op === 'start') (playing = true), (version += 1);
      return { ...state, version, seats, playing };
    },
  };
  const client = new TableClient(aiko, { key: 't', text: (k) => k, show: () => undefined, pollMs: 5 });
  client.run();
  await wait(60);
  // The plugin is updated: a fresh table, nobody seated, no game.
  seats = [];
  playing = false;
  version = 1;
  await wait(80);
  client.stop();
  assert.deepEqual(asked.filter((r) => r.op !== 'state').map((r) => r.op), ['sit', 'start', 'sit', 'start']);
});

// Regression 2026-12-19 batch 8 (N22): back from the background, «Just the
// two of us» showed the seat lobby for seconds until Core answered.
test('«Just the two of us» shows no lobby while it waits or seats, and the lobby after the game', async () => {
  const elements = fakePage();
  let answer: (s: any) => void = () => undefined;
  let playing = true;
  const aiko: Aiko = {
    lang: 'en',
    table: { guest: false, companion: false, alone: true },
    call: () => new Promise((done) => (answer = done)),
  };
  const client = new TableClient(aiko, { key: 't', text: (k) => k, show: () => undefined, pollMs: 5 });
  client.run();
  assert.equal(elements['#lobby'].hidden, true, 'no lobby before Core answers');
  const owner = { id: 'owner', name: '', kind: 'person', by: 'owner', body: true, gender: '' };
  answer({ ...state, version: 3, seats: [owner, { ...owner, id: 'her' }], playing, view: { a: 1 } });
  await wait(20);
  playing = false;
  answer({ ...state, version: 4, seats: [owner, { ...owner, id: 'her' }], playing, view: { a: 1 } });
  await wait(20);
  client.stop();
  assert.equal(elements['#lobby'].hidden, false, 'the ended game shows its lobby (New game)');
});

test('the status line stops where the top-right buttons begin (M238)', async () => {
  const { keepHudClear } = await import('../client.ts');
  const hud = { style: {} as Record<string, string> };
  const tools = { getBoundingClientRect: () => ({ left: 250 }) };
  const doc = { querySelector: (s: string) => (s === '.hud' ? hud : s === '.tools' ? tools : null) } as unknown as Document;
  const win = { innerWidth: 412, addEventListener: () => undefined } as unknown as Window;
  keepHudClear(doc, win);
  assert.equal(hud.style.right, '170px');
});

test('a hint standing under the buttons keeps the full width (roadmap 6.5.7)', async () => {
  const { keepHudClear } = await import('../client.ts');
  const hud = { style: { right: '170px' } as Record<string, string>, getBoundingClientRect: () => ({ top: 70 }) };
  const tools = { getBoundingClientRect: () => ({ left: 140, bottom: 58 }) };
  const doc = { querySelector: (s: string) => (s === '.hud' ? hud : s === '.tools' ? tools : null) } as unknown as Document;
  const win = { innerWidth: 390, addEventListener: () => undefined } as unknown as Window;
  keepHudClear(doc, win);
  assert.equal(hud.style.right, '');
});

// Aisuka M448 (2026-12-27): a game left half-way with her kept a friend from
// the table for a day; the host had no way to end it.
test('the host\'s ✕ ends a half-played game on the second press, and only the host has it', async () => {
  const page = (): { doc: any; made: any[]; tools: any } => {
    const elements = fakePage();
    const made: any[] = [];
    const other = { hidden: false };
    const tools = { children: [other] as any[], prepend: (b: any) => (tools.children.unshift(b), (b.parentElement = tools)) };
    const query = (globalThis as any).document.querySelector;
    (globalThis as any).document = {
      querySelector: (s: string) => (s === '.tools' ? tools : s === '#end-game' ? (made[0] ?? null) : query(s)),
      createElement: () => {
        const b: any = { setAttribute: () => undefined, addEventListener: (_: string, press: () => void) => (b.press = press) };
        made.push(b);
        return b;
      },
    };
    return { doc: elements, made, tools };
  };
  const asked: any[] = [];
  const open = async (over: Record<string, unknown>) => {
    asked.length = 0;
    const aiko: Aiko = { lang: 'en', call: async (r) => (asked.push(r), { ...state, ...over, ...(r.op === 'end' ? { playing: false, can_end: false } : {}) }) };
    await new TableClient(aiko, { key: 't', text: (k) => k, show: () => undefined }).send({ op: 'state' });
  };
  const friend = page();
  await open({ me: 'guest:1', can_end: false });
  assert.equal(friend.made.length, 0);

  const host = page();
  await open({ can_end: true });
  const [end] = host.made;
  assert.equal(end.textContent, '✕');
  assert.equal(end.hidden, false);
  end.press();
  assert.equal(end.textContent, 'End the game?');
  assert.equal(host.tools.children[1].hidden, true, 'the question stands alone in the row');
  assert.ok(!asked.some((r) => r.op === 'end'));
  end.press();
  await wait(5);
  assert.equal(asked.filter((r) => r.op === 'end').length, 1);
  assert.equal(end.hidden, true);
  assert.equal(host.tools.children[1].hidden, false);
});
