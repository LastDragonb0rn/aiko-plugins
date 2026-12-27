/** Battleship's rules of the screen, apart from three.js so node can test them. */
import type { TableState } from '../../_table/seats.ts';

export const SIZE = 10;
const LETTERS: Record<string, string> = { en: 'ABCDEFGHIJ', uk: 'АБВГДЕЖЗИК', ru: 'АБВГДЕЖЗИК' };

/** Column letters as players write them in this language. */
export function letters(lang: string): string {
  return LETTERS[lang] ?? LETTERS.en;
}

/** "Д5": a cell as players say it. */
export function cellName(cell: number[], lang: string): string {
  return `${letters(lang)[cell[1]] ?? '?'}${cell[0] + 1}`;
}

/** Which side a seat plays on (-1 for none). */
export function sideOf(state: TableState, seat: string): number {
  const sides = (state.view.sides ?? []) as string[][];
  return sides.findIndex((members) => members.includes(seat));
}

/** The side this page looks from: the person's own, else the first. */
export function mySide(state: TableState): number {
  return Math.max(0, sideOf(state, state.me));
}

/** The cell under a point on a sea centred at (0, 0), tile size `tile`; null off the sea. */
export function cellAt(x: number, z: number, tile: number): [number, number] | null {
  const half = (SIZE * tile) / 2;
  const col = Math.floor((x + half) / tile);
  const row = Math.floor((z + half) / tile);
  if (row < 0 || row >= SIZE || col < 0 || col >= SIZE) return null;
  return [row, col];
}

/** Whether the person may fire at this cell now. */
export function canFire(state: TableState, cell: [number, number]): boolean {
  const open = (state.legal[state.me]?.fire ?? []) as number[][];
  return open.some((c) => c[0] === cell[0] && c[1] === cell[1]);
}

/** A shot that is new since the last state drawn, to animate. */
export function newShot(before: TableState | null, after: TableState): Record<string, any> | null {
  const last = after.view.last as Record<string, any> | undefined;
  if (!last || !last.cell) return null;
  const was = before?.view.last as Record<string, any> | undefined;
  if (was && was.seat === last.seat && was.cell?.[0] === last.cell[0] && was.cell?.[1] === last.cell[1]) return null;
  return last;
}

/** What the friend's companion hears at home when the battle ends. */
export function homeNews(before: TableState | null, after: TableState, seat: string): Record<string, unknown> | null {
  if (!seat || after.view.winner === undefined || after.view.winner < 0 || (before && before.view.winner >= 0)) return null;
  if (sideOf(after, seat) < 0) return null;
  const won = after.view.winner === sideOf(after, seat);
  return { op: 'news', event: 'game', outcome: won ? 'your side won' : 'your side lost' };
}

/** What is left on each side, as she is told it (`view.standing`): decks not hit, the viewer's side first. */
export function standingNumbers(state: TableState): { mine: number; theirs: number; decks: number } | null {
  const standing = state.view.standing as { decks_left: number; decks: number }[] | undefined;
  if (!standing || standing.length !== 2) return null;
  const mine = mySide(state);
  return { mine: standing[mine].decks_left, theirs: standing[1 - mine].decks_left, decks: standing[mine].decks };
}

/** Whether the battle has begun: both fleets set (the bar shows from then on). */
export function battleOn(state: TableState): boolean {
  const ready = state.view.ready as boolean[] | undefined;
  return !!ready && ready.length > 0 && ready.every(Boolean);
}

// ---- the flat view ------------------------------------------------------------------

/** The width of the letters row and the numbers column of a flat sea, px. */
export const GUTTER = 18;
/** The biggest a flat cell gets, px. */
const MAX_CELL = 56;
/** A cell of your own sea when it is only a small map, px. */
const MAP_CELL = 9;
/** The lowest page that holds one sea over the other, px. */
export const SHORT = 640;
/** A tap target, px (Material: 48; never under 44). */
export const TAP = 48;

/**
 * Cell sizes of the flat view in a `width` x `height` area. Upright: their sea
 * as wide as the screen allows, yours smaller under it; else side by side, the
 * same size. `caption` is the height of the words above each sea. `upright`
 * is the screen's own shape: the area shrinks when the hint grows to three
 * lines, and the seas must not jump side by side then (M326). On a `short`
 * phone two seas do not fit one over the other: yours is a small map beside
 * theirs, which keeps cells a finger can aim at (M446).
 */
export function flatLayout(
  width: number,
  height: number,
  caption = 22,
  upright = width < height,
  short = false
): { stacked: boolean; cell: number; small: number; map: boolean } {
  const stacked = upright;
  if (!stacked) {
    const cell = Math.floor(Math.min(MAX_CELL, (width - 2 * GUTTER - 24) / (2 * SIZE), (height - GUTTER - caption) / SIZE));
    return { stacked, cell, small: cell, map: false };
  }
  if (short) {
    const cell = Math.floor(Math.min((width - GUTTER - 12 - MAP_CELL * SIZE) / SIZE, (height - GUTTER - caption) / SIZE));
    const small = Math.floor(Math.min(cell * 0.62, (width - GUTTER - 12 - cell * SIZE) / SIZE));
    return { stacked: false, cell, small, map: true };
  }
  const gap = 12;
  let cell = Math.floor(Math.min(MAX_CELL, (width - GUTTER) / SIZE));
  const room = (c: number) => (height - c * SIZE - 2 * GUTTER - 2 * caption - gap) / SIZE;
  // Your own sea needs 12 px cells at least; their sea gives up height for it.
  while (cell > 12 && room(cell) < 12) cell -= 1;
  const small = Math.max(8, Math.floor(Math.min(cell * 0.62, room(cell))));
  return { stacked, cell, small, map: false };
}

/** A cell as a key. */
export const key = (cell: number[]) => `${cell[0]},${cell[1]}`;

/** What each cell of a sea shows on the flat view. */
export function cellMarks(sea: Record<string, any>): Map<string, 'ship' | 'sunk' | 'hit' | 'miss' | 'dot'> {
  const marks = new Map<string, 'ship' | 'sunk' | 'hit' | 'miss' | 'dot'>();
  for (const s of (sea.ships ?? []) as number[][][]) for (const c of s) marks.set(key(c), 'ship');
  for (const c of (sea.cleared ?? []) as number[][]) marks.set(key(c), 'dot');
  for (const c of (sea.misses ?? []) as number[][]) marks.set(key(c), 'miss');
  for (const c of (sea.hits ?? []) as number[][]) marks.set(key(c), 'hit');
  for (const s of (sea.sunk ?? []) as number[][][]) for (const c of s) marks.set(key(c), 'sunk');
  return marks;
}

/**
 * The flat view aims first and fires on «Fire» (a wrong tap on a small cell
 * only moves the aim). The aim stays while that cell can still be fired at.
 */
export function aimAt(state: TableState | null, cell: [number, number] | null): [number, number] | null {
  return state && cell && canFire(state, cell) ? cell : null;
}

/** The aim moved one open cell in a direction, past cells already shot; where it was if none. */
export function nudge(state: TableState, aim: [number, number], dr: number, dc: number): [number, number] {
  let [r, c] = aim;
  for (;;) {
    r += dr;
    c += dc;
    if (r < 0 || r >= SIZE || c < 0 || c >= SIZE) return aim;
    if (canFire(state, [r, c])) return [r, c];
  }
}

/** The move «Fire» sends: only at a cell aimed at and still open, on the person's turn. */
export function fireMove(state: TableState | null, aim: [number, number] | null): Record<string, unknown> | null {
  if (!state || !aim || !state.playing || !state.waiting.includes(state.me) || !canFire(state, aim)) return null;
  return { op: 'act', seat: state.me, action: 'fire', cell: aim };
}
