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

/** A box on the screen, in pixels. */
export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

const GAP = 6;

function overlaps(a: Box, b: Box): boolean {
  return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
}

/**
 * Where a seat's label goes so it never lies over a sea (aisuka M179): it
 * covered the last rows of your own sea and the first of theirs on a phone.
 * `y` is the label's bottom edge; a label over a sea moves just below it, or
 * just above it when below would run past `maxBottom`. Returns the new bottom.
 */
export function clearOfSeas(
  x: number,
  y: number,
  width: number,
  height: number,
  seas: Box[],
  minTop: number,
  maxBottom: number
): number {
  const at = (top: number) => ({ left: x - width / 2, right: x + width / 2, top: top - height, bottom: top });
  const free = (top: number) => top - height >= minTop && top <= maxBottom && !seas.some((s) => overlaps(at(top), s));
  const wanted = y;
  for (let tries = 0; tries < seas.length + 1; tries += 1) {
    const sea = seas.find((s) => overlaps(at(y), s));
    if (!sea) return y;
    const below = sea.bottom + GAP + height;
    const above = sea.top - GAP;
    if (below <= maxBottom && below > y) y = below;
    else if (above - height >= minTop && above < y) y = above;
    else break;
  }
  if (!seas.some((s) => overlaps(at(y), s))) return y;
  // Boxed in (a label placed before took the gap, N5): the nearest free spot
  // just above or below anything in the way, else where it was.
  const spots = seas.flatMap((s) => [s.bottom + GAP + height, s.top - GAP]).filter(free);
  spots.sort((a, b) => Math.abs(a - wanted) - Math.abs(b - wanted));
  return spots[0] ?? y;
}

/**
 * Where a label goes across: where it is, unless it lies on a label placed
 * before it; then just beside that one, on whichever side keeps it on screen
 * and off the seas. With no room beside it, the two share the row, each moved
 * half the way (`moved` is the new centre of the label placed before).
 * M237: on a phone both labels were pushed to the same spot between the seas.
 */
export function besideLabels(
  x: number,
  y: number,
  width: number,
  height: number,
  taken: Box[],
  seas: Box[],
  screenWidth: number
): { x: number; moved?: { index: number; x: number } } {
  const at = (cx: number) => ({ left: cx - width / 2, right: cx + width / 2, top: y - height, bottom: y });
  const onScreen = (left: number, right: number) => left >= 4 && right <= screenWidth - 4;
  const clear = (cx: number) => onScreen(cx - width / 2, cx + width / 2) && ![...taken, ...seas].some((b) => overlaps(at(cx), b));
  const hit = taken.findIndex((b) => overlaps(at(x), b));
  if (hit < 0) return { x };
  const spots = taken.flatMap((b) => [b.right + GAP + width / 2, b.left - GAP - width / 2]).filter(clear);
  spots.sort((a, b) => Math.abs(a - x) - Math.abs(b - x));
  if (spots.length) return { x: spots[0] };
  const other = taken[hit];
  const otherWidth = other.right - other.left;
  const total = otherWidth + GAP + width;
  const start = Math.max(4, Math.min(screenWidth - 4 - total, (other.left + other.right) / 2 - total / 2));
  // The one placed before keeps its side: left when the new one came from its right, else right.
  if (x >= (other.left + other.right) / 2) return { x: start + otherWidth + GAP + width / 2, moved: { index: hit, x: start + otherWidth / 2 } };
  return { x: start + width / 2, moved: { index: hit, x: start + width + GAP + otherWidth / 2 } };
}
