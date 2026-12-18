// Her own VRM on the board (Aiko case D140): a board asks the app for the
// character's VRM and she wears it; until then, without one, or with an app
// too old to hand it over, her built figure plays; Jarvis stays an orb.
import assert from 'node:assert/strict';
import { test } from 'node:test';

// The built figures draw their eyes on a canvas; node has none, so a canvas
// that takes every drawing call and draws nothing stands in.
const noop = new Proxy(() => {}, { get: (_target, key) => (key === 'createLinearGradient' ? () => ({ addColorStop() {} }) : noop) });
(globalThis as Record<string, unknown>).document = {
  createElement: () => ({ width: 0, height: 0, getContext: () => noop }),
};
const { boardPlayers, Player, AIKO, PLAYER_SCALE } = await import('../player.ts');

const tick = () => new Promise((done) => setTimeout(done, 0));

test('a board without her VRM: the built figures, at board scale', async () => {
  const { her, you } = boardPlayers({ character: { body: true, orb: '' } });
  assert.equal(her.wearing, false);
  assert.equal(you.wearing, false);
  assert.equal(her.root.scale.x, PLAYER_SCALE);
  her.update(1 / 60, 1, 1, 0);
  assert.ok(her.carrySpot.position.y > 0.7, 'the piece rides on top of her head');
});

test('the app has no VRM for her (none set): the built figure stays', async () => {
  let asked = 0;
  const { her } = boardPlayers({ character: { body: true, orb: '' }, avatar: async () => (asked++, null) });
  await tick();
  assert.equal(asked, 1);
  assert.equal(her.wearing, false);
});

test('a VRM that will not load leaves the built figure playing', async () => {
  const warn = console.warn;
  const warned: unknown[] = [];
  console.warn = (...args: unknown[]) => void warned.push(args);
  try {
    const { her } = boardPlayers({ character: { body: true, orb: '' }, avatar: async () => new ArrayBuffer(12) });
    await tick();
    await tick();
    assert.equal(her.wearing, false);
    assert.equal(warned.length, 1);
  } finally {
    console.warn = warn;
  }
});

test('a character with no body is an orb and never asks for a VRM', async () => {
  let asked = 0;
  const { her } = boardPlayers({ character: { body: false, orb: '#4aa3ff' }, avatar: async () => (asked++, new ArrayBuffer(4)) });
  await tick();
  assert.equal(asked, 0);
  await her.wear(new ArrayBuffer(4));
  assert.equal(her.wearing, false);
});

test('the person is a figure in her style, posed by the same joints', () => {
  const her = new Player(AIKO);
  for (let i = 0; i < 10; i++) her.update(0.05, 0, 0, 0, 1);
  her.react('cheer');
  her.update(0.1, 0, 0, 0);
  assert.ok(her.root.children.length > 0);
});
