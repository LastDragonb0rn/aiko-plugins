import assert from 'node:assert/strict';
import { test } from 'node:test';

import { barLabel, showBar, whiteFill } from '../winbar.ts';

test('the label names the side ahead, or = when even', () => {
  assert.equal(barLabel(50), '=');
  assert.equal(barLabel(77), '77%');
  assert.equal(barLabel(10), '90%');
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
  showBar(view, 70, false, 'White 70%, black 30%');
  assert.equal(fill.style.height, '70%');
  assert.equal(label.textContent, '70%');
  assert.ok(bar.classList.has('flipped'));
  assert.equal(bar.attributes.get('aria-label'), 'White 70%, black 30%');
  showBar(view, null, true, '');
  assert.equal(bar.hidden, true);
  assert.equal(label.hidden, true);
});
