// The card table page: a spinner before the big script, the game named by
// the plugin in the page, and every word in English, Ukrainian and Russian.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const main = readFileSync(new URL('../main.ts', import.meta.url), 'utf8');
const logic = readFileSync(new URL('../logic.ts', import.meta.url), 'utf8');

(globalThis as any).window = { aiko: { lang: 'ru' } };
const { text, KEYS } = await import('../words.ts');
const say = (lang: string, key: string, values = {}) => {
  (globalThis as any).window.aiko.lang = lang;
  return text(key, values);
};

test('the page paints a spinner before the script runs, and the table removes it', () => {
  assert.match(html, /<div id="boot"/);
  assert.match(html, /<script type="module">\/\*BUNDLE\*\/<\/script>/);
  assert.match(main, /querySelector\('#boot'\)\?\.remove\(\)/);
});

test('the plugin names the game in the page body, outside the bundle', () => {
  // A string literal in the bundle would be folded by the minifier.
  assert.match(html, /<body data-game="\/\*GAME\*\/">/);
  assert.match(main, /document\.body\.dataset\.game/);
});

test('every word on the page is translated', () => {
  for (const key of KEYS) {
    assert.notEqual(say('uk', key), key, `uk: ${key}`);
    assert.notEqual(say('ru', key), key, `ru: ${key}`);
  }
  const used = [
    ...[...main.matchAll(/\btext\('([^']+)'/g)].map((m) => m[1]),
    ...[...logic.matchAll(/label: '([^']+)'/g)].map((m) => m[1]),
  ];
  for (const key of used) assert.ok(KEYS.includes(key), `untranslated: ${key}`);
  assert.equal(say('ru', 'Call {n}', { n: 20 }), 'Колл 20');
  assert.equal(say('en', 'Call {n}', { n: 20 }), 'Call 20');
});

test('the person\'s own win is said to them, not about them', () => {
  assert.equal(say('ru', 'You won {n}', { n: 40 }), 'Вы выигрываете 40');
  assert.match(main, /seat === state\.me \? text\('You won \{n\}'/);
});

// «2D / 3D» (roadmap 6.5.7). Owner, 2026-12-20: small targets on a phone are
// almost impossible to hit, so a phone held upright starts on the flat view;
// the cards in the hand and the buttons are a finger big in both views.
test('the hand and the buttons are a finger big; the view switch is kept per game', () => {
  assert.match(html, /\.card \{ width: 52px; height: 74px;/);
  assert.match(html, /#actions button \{ min-height: 44px; \}/);
  assert.match(main, /chosenView\(GAME, /);
  assert.match(main, /switchView\(GAME, mode\)/);
  assert.doesNotMatch(main, /placeLabel/);
  for (const id of ['view', 'standing', 'lead', 'tags-mine', 'tags-theirs', 'flat']) assert.match(html, new RegExp(`id="${id}"`), id);
});

test('the new words are in uk, ru, es and ja', () => {
  for (const lang of ['uk', 'ru', 'es', 'ja']) {
    for (const key of ['Chips: yours {mine}, the most of the others {theirs}', 'Cards in hand: yours {mine}, the fewest of the others {theirs} (fewer is better)', 'Deck: {n}', 'Show in 3D', 'Show flat, from above']) {
      assert.notEqual(say(lang, key), key, `${lang}: ${key}`);
    }
  }
});

// CD18: every table goes through the keeper, so no path paints past an ended bout.
test('an ended bout is painted first, over the lobby too, and says how it ended', () => {
  assert.match(main, /show: \(state\) => bouts\.show\(state\)/);
  assert.match(html, /body\.bout-ended #lobby \{ display: none; \}/);
  assert.equal(say('ru', 'Beaten: the cards leave the table'), 'Бито: карты уходят со стола');
  assert.equal(say('uk', '{name} takes the cards', { name: 'Джарвіс' }), 'Джарвіс бере карти');
});

// CD18: the card on top covered the suit of the card it beat, in both views.
test('a beaten card keeps its rank and suit in sight', () => {
  assert.match(html, /\.felt \.pair \.card \+ \.card \{ position: absolute; left: 10px; top: 56px;/); // rank and suit take 54px
  assert.match(main, /new THREE\.Vector3\(0\.05, 0, 0\.25\)/); // and 0.23 of the 0.5 in 3D
});
