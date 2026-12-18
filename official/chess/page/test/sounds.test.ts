// NZ, 2026-12-12: the board needs sound: a knock when a piece is put down,
// a crack when a taken piece breaks apart, and the rest. All made on the spot
// with Web Audio (no sound files, nothing to license). Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Sounds, type SoundKind } from '../sounds.ts';

/** Just enough of an AudioContext to count what gets played. */
class FakeAudio {
  started = 0;
  resumed = 0;
  state = 'suspended';
  currentTime = 0;
  sampleRate = 44100;
  destination = {};
  private node() {
    const param = () => ({ value: 0, setValueAtTime() {}, linearRampToValueAtTime() {}, exponentialRampToValueAtTime() {}, setTargetAtTime() {} });
    return {
      gain: param(), frequency: param(), Q: param(), playbackRate: param(), detune: param(),
      type: '', buffer: null as unknown, loop: false,
      connect: (n: unknown) => n,
      start: () => { this.started += 1; },
      stop: () => undefined,
    };
  }
  createGain() { return this.node(); }
  createOscillator() { return this.node(); }
  createBiquadFilter() { return this.node(); }
  createBufferSource() { return this.node(); }
  createBuffer(_c: number, length: number) { return { getChannelData: () => new Float32Array(length) }; }
  resume() { this.resumed += 1; this.state = 'running'; return Promise.resolve(); }
}

const KINDS: SoundKind[] = ['lift', 'place', 'shatter', 'step', 'check', 'win', 'lose', 'slide', 'bump', 'crown'];

test('every sound plays something once sound is on', () => {
  const audio = new FakeAudio();
  const sounds = new Sounds(() => audio as unknown as AudioContext);
  sounds.unlock();
  for (const kind of KINDS) {
    const before = audio.started;
    sounds.play(kind);
    assert.ok(audio.started > before, `${kind} played nothing`);
  }
  assert.equal(audio.resumed, 1);
});

test('with sound off nothing plays, and no audio is even opened', () => {
  let opened = 0;
  const sounds = new Sounds(() => {
    opened += 1;
    return new FakeAudio() as unknown as AudioContext;
  });
  sounds.on = false;
  sounds.unlock();
  for (const kind of KINDS) sounds.play(kind);
  assert.equal(opened, 0);
});

test('a page without Web Audio stays quiet instead of failing', () => {
  const sounds = new Sounds(() => {
    throw new Error('no audio here');
  });
  sounds.unlock();
  sounds.play('place');
});
