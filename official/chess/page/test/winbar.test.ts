import assert from 'node:assert/strict';
import { test } from 'node:test';

import { barLabel, showBar, whiteFill } from '../winbar.ts';

// Bug (tablet run 2026-12-19): the label showed "77%" with no side, so nobody knew who was ahead.
const words = (key: string, values: Record<string, string> = {}) =>
  key.replace('{n}', values.n ?? '').replace('White', 'Білі').replace('Black', 'Чорні');

test('the label names the side ahead, or = when even', () => {
  assert.equal(barLabel(50, words), '=');
  assert.equal(barLabel(77, words), 'Білі 77%');
  assert.equal(barLabel(10, words), 'Чорні 90%');
});

test('both colours stay visible at the ends', () => {
  assert.equal(whiteFill(0), 3);
  assert.equal(whiteFill(100), 97);
  assert.equal(whiteFill(62), 62);
});

function fakeElement() {
  const classes = new Set<string>();
  const attributes = new Map<string, string>();
  return {
    hidden: false,
    textContent: '',
    title: '',
    style: { height: '' },
    classList: { toggle: (name: string, on: boolean) => (on ? classes.add(name) : classes.delete(name)), has: (n: string) => classes.has(n) },
    setAttribute: (name: string, value: string) => attributes.set(name, value),
    attributes,
  };
}

test('the bar fills with white, turns over for black, hides when off', () => {
  const bar = fakeElement();
  const fill = fakeElement();
  const label = fakeElement();
  const view = { bar, fill, label } as never;
  showBar(view, 70, false, 'White 70%, black 30%', words);
  assert.equal(fill.style.height, '70%');
  assert.equal(label.textContent, 'Білі 70%');
  assert.ok(bar.classList.has('flipped'));
  assert.equal(bar.attributes.get('aria-label'), 'White 70%, black 30%');
  showBar(view, null, true, '', words);
  assert.equal(bar.hidden, true);
  assert.equal(label.hidden, true);
});
