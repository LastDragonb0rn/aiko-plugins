/** Reversi's rules of the screen, apart from three.js so node can test them. */
import type { TableState } from '../../_table/seats.ts';

export const SIZE = 8;

export function sideOf(state: TableState, seat: string): number {
  return ((state.view.sides ?? []) as string[][]).findIndex((m) => m.includes(seat));
}

/** The side this page looks from: the person's own, else the first. */
export function mySide(state: TableState): number {
  return Math.max(0, sideOf(state, state.me));
}

/** The cell under a point on the board centred at (0, 0), tile size `tile`; null off the board. */
export function cellAt(x: number, z: number, tile: number): [number, number] | null {
  const half = (SIZE * tile) / 2;
  const col = Math.floor((x + half) / tile);
  const row = Math.floor((z + half) / tile);
  return row < 0 || row >= SIZE || col < 0 || col >= SIZE ? null : [row, col];
}

export function canPlace(state: TableState, cell: [number, number]): boolean {
  return ((state.legal[state.me]?.place ?? []) as number[][]).some((c) => c[0] === cell[0] && c[1] === cell[1]);
}

/** The move new since the last state drawn, to animate: the disc put down and the ones it turned. */
export function newMove(before: TableState | null, after: TableState): Record<string, any> | null {
  const last = after.view.last as Record<string, any> | undefined;
  if (!before || !last?.cell) return null;
  const was = before.view.last as Record<string, any> | undefined;
  if (was?.cell && was.cell[0] === last.cell[0] && was.cell[1] === last.cell[1] && was.seat === last.seat) return null;
  return last;
}

/** "e4": a cell as players write it. */
export function cellName(cell: number[]): string {
  return `${'abcdefgh'[cell[1]]}${cell[0] + 1}`;
}

/** What the friend's companion hears at home when the game ends. */
export function homeNews(before: TableState | null, after: TableState, seat: string): Record<string, unknown> | null {
  if (!seat || !after.view.over || before?.view.over) return null;
  const side = sideOf(after, seat);
  if (side < 0) return null;
  const [dark, light] = after.view.counts as number[];
  const result = after.view.winner === -2 ? 'a draw' : after.view.winner === side ? 'your side won' : 'your side lost';
  return { op: 'news', event: 'game', outcome: `${result}, ${dark}:${light}` };
}
