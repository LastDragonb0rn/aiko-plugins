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
