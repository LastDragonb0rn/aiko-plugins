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
