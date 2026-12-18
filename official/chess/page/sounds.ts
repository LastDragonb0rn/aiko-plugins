// The board's sounds, made on the spot with Web Audio: no sound files, so
// nothing to license or download. Wooden knocks for the pieces, a dry crack
// and scattering chips when a piece breaks, soft steps, a chime on check.

export type SoundKind = 'lift' | 'place' | 'shatter' | 'step' | 'check' | 'win' | 'lose' | 'slide' | 'bump' | 'crown';

export class Sounds {
  /** Whether the board makes sound (the plugin keeps the choice). */
  on = true;
  private audio: AudioContext | null = null;
  private failed = false;
  private noiseBuffer: AudioBuffer | null = null;
  private readonly open: () => AudioContext;

  constructor(open: () => AudioContext = () => new AudioContext()) {
    this.open = open;
  }

  /** Browsers start audio only after a tap: call this from one. */
  unlock(): void {
    const audio = this.context();
    if (audio && audio.state !== 'running') void audio.resume().catch(() => undefined);
  }

  /** `seconds` is how long a slide lasts (a piece pushed across the board). */
  play(kind: SoundKind, volume = 1, seconds = 0.5): void {
    const audio = this.context();
    if (!audio) return;
    const at = audio.currentTime + 0.005;
    switch (kind) {
      case 'lift':
        this.knock(audio, at, 1400, 0.05, 0.18 * volume);
        break;
      case 'place':
        // A wooden piece on a wooden board: a short bright click over a low thud.
        this.knock(audio, at, 950, 0.07, 0.55 * volume);
        this.tone(audio, at, 170, 0.09, 0.35 * volume, 'sine', 120);
        break;
      case 'shatter':
        // The hit, the crack, then chips landing here and there.
        this.tone(audio, at, 110, 0.18, 0.5 * volume, 'sine', 60);
        this.noise(audio, at, 0.22, 3200, 0.6 * volume, 'highpass');
        for (let i = 0; i < 9; i += 1) {
          this.knock(audio, at + 0.06 + Math.random() * 0.7, 1800 + Math.random() * 2600, 0.025, (0.08 + Math.random() * 0.14) * volume);
        }
        break;
      case 'step':
        this.knock(audio, at, 420 + Math.random() * 80, 0.04, 0.07 * volume);
        break;
      case 'check':
        this.tone(audio, at, 880, 0.35, 0.18 * volume, 'triangle');
        this.tone(audio, at + 0.14, 1174.7, 0.45, 0.16 * volume, 'triangle');
        break;
      case 'slide':
        // Wood scraping over wood, like a sledge on packed snow: a low hiss
        // that swells and dies away with the push.
        this.hiss(audio, at, Math.max(0.15, seconds), 0.22 * volume);
        break;
      case 'bump':
        // One piece knocks another off the board: a hard clack.
        this.knock(audio, at, 1600, 0.06, 0.6 * volume);
        this.tone(audio, at, 220, 0.12, 0.3 * volume, 'sine', 140);
        break;
      case 'crown':
        // A second piece set on top, and a bright little chime.
        this.knock(audio, at, 900, 0.07, 0.5 * volume);
        [784, 1174.7].forEach((f, i) => this.tone(audio, at + 0.08 + i * 0.1, f, 0.35, 0.14 * volume, 'triangle'));
        break;
      case 'win':
        [523.3, 659.3, 784, 1046.5].forEach((f, i) => this.tone(audio, at + i * 0.12, f, 0.4, 0.15 * volume, 'triangle'));
        break;
      case 'lose':
        [392, 349.2, 311.1].forEach((f, i) => this.tone(audio, at + i * 0.18, f, 0.45, 0.14 * volume, 'sine'));
        break;
    }
  }

  private context(): AudioContext | null {
    if (!this.on || this.failed) return null;
    if (!this.audio) {
      try {
        this.audio = this.open();
      } catch {
        this.failed = true;
        return null;
      }
    }
    return this.audio;
  }

  /** A short filtered noise burst: the "tock" of wood on wood. */
  private knock(audio: AudioContext, at: number, freq: number, length: number, gain: number): void {
    this.noise(audio, at, length, freq, gain, 'bandpass', 6);
  }

  /** A long, soft, low-passed scrape that rises then fades. */
  private hiss(audio: AudioContext, at: number, length: number, gain: number): void {
    const source = audio.createBufferSource();
    source.buffer = this.whiteNoise(audio);
    const filter = audio.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.setValueAtTime(700, at);
    filter.Q.setValueAtTime(0.7, at);
    const amp = audio.createGain();
    amp.gain.setValueAtTime(0.0001, at);
    amp.gain.exponentialRampToValueAtTime(gain, at + Math.min(0.12, length / 3));
    amp.gain.exponentialRampToValueAtTime(0.0001, at + length);
    source.loop = true;
    source.connect(filter).connect(amp).connect(audio.destination);
    source.start(at);
    source.stop(at + length + 0.02);
  }

  private noise(audio: AudioContext, at: number, length: number, freq: number, gain: number, type: BiquadFilterType, q = 0.8): void {
    const source = audio.createBufferSource();
    source.buffer = this.whiteNoise(audio);
    const filter = audio.createBiquadFilter();
    filter.type = type;
    filter.frequency.setValueAtTime(freq, at);
    filter.Q.setValueAtTime(q, at);
    const amp = audio.createGain();
    amp.gain.setValueAtTime(gain, at);
    amp.gain.exponentialRampToValueAtTime(0.0001, at + length);
    source.connect(filter).connect(amp).connect(audio.destination);
    source.start(at);
    source.stop(at + length + 0.02);
  }

  private tone(audio: AudioContext, at: number, freq: number, length: number, gain: number, type: OscillatorType, slideTo?: number): void {
    const osc = audio.createOscillator();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, at);
    if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo, at + length);
    const amp = audio.createGain();
    amp.gain.setValueAtTime(0.0001, at);
    amp.gain.exponentialRampToValueAtTime(gain, at + 0.008);
    amp.gain.exponentialRampToValueAtTime(0.0001, at + length);
    osc.connect(amp).connect(audio.destination);
    osc.start(at);
    osc.stop(at + length + 0.02);
  }

  private whiteNoise(audio: AudioContext): AudioBuffer {
    if (!this.noiseBuffer) {
      const length = Math.floor(audio.sampleRate * 1);
      this.noiseBuffer = audio.createBuffer(1, length, audio.sampleRate);
      const data = this.noiseBuffer.getChannelData(0);
      for (let i = 0; i < length; i += 1) data[i] = Math.random() * 2 - 1;
    }
    return this.noiseBuffer;
  }
}
