// «2D / 3D» and the «who is winning» bar (roadmap 6.5.7). Owner, 2026-12-20:
// the small cells of a 3D table are almost impossible to hit on a phone, so a
// phone held upright starts flat; a tablet and a PC start in 3D; the choice
// is kept per device.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { chosenView, defaultView, leadShare, switchView, VIEW_WORDS } from '../view.ts';

test('the view a device starts on: flat on a phone held upright, 3D on a tablet and a PC', () => {
  assert.equal(defaultView(390, 844), 'flat', 'iPhone upright');
  assert.equal(defaultView(412, 915), 'flat', 'Android phone upright');
  assert.equal(defaultView(844, 390), '3d', 'a phone on its side');
  assert.equal(defaultView(800, 1280), '3d', 'tablet upright');
  assert.equal(defaultView(1280, 800), '3d', 'tablet on its side');
  assert.equal(defaultView(1920, 1080), '3d', 'PC');
});

test('the switch is remembered for this device, per game', () => {
  const disk = new Map<string, string>();
  (globalThis as any).localStorage = { getItem: (k: string) => disk.get(k) ?? null, setItem: (k: string, v: string) => disk.set(k, v) };
  assert.equal(chosenView('sea-test', 390, 844), 'flat');
  assert.equal(switchView('sea-test', 'flat'), '3d');
  assert.equal(disk.get('aiko.sea-test.view'), '3d');
  assert.equal(chosenView('sea-test', 390, 844), '3d', 'a phone that chose 3D stays in 3D');
  assert.equal(switchView('sea-test', '3d'), 'flat');
  assert.equal(chosenView('sea-test', 1280, 800), 'flat', 'a PC that chose flat stays flat');
  assert.equal(chosenView('other-test', 1280, 800), '3d', 'another game keeps its own default');
  delete (globalThis as any).localStorage;
});

test('the bar is the viewer\'s share of what is left on both sides', () => {
  assert.equal(leadShare(20, 20), 0.5);
  assert.equal(leadShare(15, 5), 0.75);
  assert.equal(leadShare(0, 7), 0);
  assert.equal(leadShare(0, 0), 0.5);
});

test('the switch speaks every language of the table pages', () => {
  for (const [key, words] of Object.entries(VIEW_WORDS)) {
    for (const lang of ['uk', 'ru', 'es', 'ja'] as const) assert.ok(words[lang] && words[lang] !== key, `${lang}: ${key}`);
  }
});

test('a bar where less is better (pips to go) fills by the other side\'s number', async () => {
  const { drawLead } = await import('../view.ts');
  // Just enough of a DOM for the bar.
  const el = () => {
    const node: any = { children: [] as any[], style: {} as Record<string, string>, attrs: {} as Record<string, string>, textContent: '', className: '' };
    node.append = (...kids: any[]) => node.children.push(...kids);
    node.setAttribute = (k: string, v: string) => (node.attrs[k] = v);
    Object.defineProperty(node, 'innerHTML', { set: () => (node.children = []) });
    return node;
  };
  (globalThis as any).document = { createElement: el };
  const bar = el();
  drawLead(bar, 60, 140, 'Pips', true);
  assert.equal(bar.children[0].textContent, '60', 'your own number stays on the left');
  assert.equal(bar.children[1].children[0].style.width, '70.0%', 'fewer pips: the longer part');
  drawLead(bar, 60, 140, 'Discs');
  assert.equal(bar.children[1].children[0].style.width, '30.0%');
  delete (globalThis as any).document;
});
