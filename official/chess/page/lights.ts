// How the board is lit: plain numbers, no three.js, so it can be tested on
// its own (the checkers board uses it too).
//
// NZ, 2026-12-18 (chess 1.4.5, aisuka case M168): "they play in the dark".
// One sun from a fixed corner lit the players' backs whenever the person sat
// on black, the sky light under the board was near black, and a weak rim
// left the dark clothes melting into the dark wood. Now the key light always
// comes from over the person's shoulder, a soft fill lifts the shadow side,
// a cool rim from the far side outlines the figures, and the light from
// below is the warm bounce of the wooden board. A light theme gets more of
// the soft light and less contrast; a dark one a stronger outline.

/** One light: colour, strength and where it shines from (x, y, z). */
export interface Lamp {
  color: string;
  intensity: number;
  position: [number, number, number];
}

export interface LightPlan {
  /** Tone mapping exposure. */
  exposure: number;
  /** Light from all around: the sky's colour above, the board's bounce below. */
  hemisphere: { sky: string; ground: string; intensity: number };
  /** The key light, the one that casts the shadows. */
  key: Lamp;
  /** Lifts the shadow side, no shadows of its own. */
  fill: Lamp;
  /** From behind the figures, outlining them against the board. */
  rim: Lamp;
  shadow: {
    /** Shadow map side, in pixels: smaller on a tablet or phone. */
    mapSize: number;
    /** Blur of the shadow's edge (PCF), in shadow map pixels. */
    radius: number;
    /** How dark a shadow is, 0..1: never black. */
    intensity: number;
  };
  /** The most device pixels per CSS pixel the board is drawn at. */
  pixelRatio: number;
}

/** Relative luminance of a `#rgb` / `#rrggbb` colour, 0..1; 0 for anything else. */
export function luminance(color: string): number {
  const hex = color.trim().replace(/^#/, '');
  const full = hex.length === 3 ? [...hex].map((c) => c + c).join('') : hex;
  if (!/^[0-9a-f]{6}$/i.test(full)) return 0;
  const channel = (i: number) => {
    const v = parseInt(full.slice(i, i + 2), 16) / 255;
    return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * channel(0) + 0.7152 * channel(2) + 0.0722 * channel(4);
}

/**
 * The lights for a theme and for where the person sits.
 *
 * @param ground The theme's background colour (`--ground`).
 * @param side Where the person looks from: 1 on white's side (+z), -1 on black's.
 * @param mobile A touch device (the Galaxy Tab A 10.5 must keep up).
 */
export function lightPlan(ground: string, side: number, mobile: boolean): LightPlan {
  const s = side < 0 ? -1 : 1;
  const light = luminance(ground) > 0.4;
  return {
    // A light theme sits the board on a near-white page: lit as for a dark
    // one, it read as dim and grey beside it (M168, emulator, chess 1.6.1).
    exposure: light ? 1.5 : 1.2,
    hemisphere: { sky: '#fffaf2', ground: '#7a5c44', intensity: light ? 2.3 : 1.6 },
    // High over the person's left shoulder, so faces and fronts are lit.
    key: { color: '#fff3e0', intensity: light ? 3.2 : 2.9, position: [-4, 11, 7 * s] },
    fill: { color: '#e4ecff', intensity: light ? 1.1 : 0.75, position: [7, 4, 5 * s] },
    // Low from the far side: a bright edge along heads, shoulders and pieces.
    rim: { color: '#c7d6ff', intensity: light ? 1.1 : 1.8, position: [3, 5, -10 * s] },
    shadow: { mapSize: mobile ? 1024 : 2048, radius: mobile ? 3 : 4, intensity: light ? 0.6 : 0.75 },
    pixelRatio: mobile ? 1.5 : 2,
  };
}
