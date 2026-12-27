/** The nardy board's rules of the screen, apart from three.js so node can test them. */
import type { TableState } from '../../_table/seats.ts';

export interface Move {
  at: number;
  to: number | 'off';
  die: number;
}

/** Which side a seat plays on (-1 for none). */
export function sideOf(state: TableState, seat: string): number {
  return ((state.view.sides ?? []) as string[][]).findIndex((m) => m.includes(seat));
}

/** The side this page looks from: the person's own, else the first. */
export function mySide(state: TableState): number {
  return Math.max(0, sideOf(state, state.me));
}

/**
 * Where a board point is drawn, seen from `side`: that side's head at the
 * near right, its track running right to left along the near row (slots
 * 0-11), then left to right along the far row (12-23), ending in its home
 * at the far right.
 */
export function slotOf(point: number, side: number): number {
  return (((point - 12 * side) % 24) + 24) % 24;
}

/** The person's moves from a point: where each die takes the checker. */
export function movesFrom(state: TableState, point: number): Move[] {
  const all = (state.legal[state.me]?.move ?? []) as Move[];
  return all.filter((m) => m.at === point);
}

/** Points the person may move a checker from now. */
export function movable(state: TableState): Set<number> {
  return new Set(((state.legal[state.me]?.move ?? []) as Move[]).map((m) => m.at));
}

/** Checker moves new since the last state drawn, in order, to animate (with the side that made them). */
export function newMoves(before: TableState | null, after: TableState): { side: number; moves: Move[] } | null {
  if (!before || !before.view.board) return null;
  const v = after.view;
  const b = before.view;
  if (v.turn === b.turn) {
    const fresh = (v.moved as Move[]).slice((b.moved as Move[]).length);
    return fresh.length ? { side: v.turn, moves: fresh } : null;
  }
  const last = v.last as { side: number; moved: Move[] } | undefined;
  if (!last || last.side !== b.turn) return null;
  const fresh = last.moved.slice((b.moved as Move[]).length);
  return fresh.length ? { side: last.side, moves: fresh } : null;
}

/** Whether the dice were rolled anew (a new turn) since the last state drawn. */
export function rolledAgain(before: TableState | null, after: TableState): boolean {
  return !!after.view.rolled && (!before?.view.rolled || before.view.turn !== after.view.turn);
}

/** What the friend's companion hears at home when the game ends. */
export function homeNews(before: TableState | null, after: TableState, seat: string): Record<string, unknown> | null {
  const w = after.view.winner;
  if (!seat || w === undefined || w < 0 || (before && before.view.winner >= 0)) return null;
  if (sideOf(after, seat) < 0) return null;
  const won = w === sideOf(after, seat);
  return { op: 'news', event: 'game', outcome: (won ? 'your side won' : 'your side lost') + (after.view.mars ? ' with a mars' : '') };
}

// ---- the flat view and the «who is winning» bar (roadmap 6.5.7) ----------------------

/**
 * Where a slot stands on the flat board, which is upright so each point is a
 * full-width row a finger can hit (44 px or more on a 390 x 844 phone; 24
 * points side by side would be 28 px). The near row of the 3D board is the
 * right column, its head (slot 0) at the bottom; the far row is the left
 * column, slot 12 at the top, so the track runs up the right and down the
 * left to its home at the bottom left. `row` counts from the top, 0-11; the
 * bar lies between rows 5 and 6.
 */
export function flatPlace(slot: number): { column: 'left' | 'right'; row: number } {
  return slot < 12 ? { column: 'right', row: 11 - slot } : { column: 'left', row: slot - 12 };
}

/** A point's row height, px, when 12 rows share `height` (the bar not counted). */
export function flatRow(height: number): number {
  return Math.max(16, Math.min(64, Math.floor(height / 12)));
}

/** Room for the padding and the «15» beside a tall stack, px. */
const STACK_EXTRA = 36;
/** How much of a checker the next one covers. */
const LAP = 0.4;

/**
 * A checker's size and the overlap of the next one, px: five and their count
 * stay inside a point `width` wide (aisuka M449).
 */
export function flatChecker(row: number, width: number): { size: number; lap: number } {
  const size = Math.floor(Math.min(row * 0.86, (width - STACK_EXTRA) / (5 - 4 * LAP)));
  return { size, lap: Math.round(size * LAP) };
}

/** Pips left to go on each side, the viewer's first: the numbers she is told (fewer is better). */
export function standingNumbers(state: TableState): { mine: number; theirs: number } | null {
  const pips = state.view.pips as number[] | undefined;
  if (!pips || pips.length < 2) return null;
  const me = mySide(state);
  return { mine: pips[me], theirs: pips[1 - me] };
}
