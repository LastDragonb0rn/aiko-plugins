// The flat checkers board (roadmap 6.5.7): the board seen from above, the
// person's side at the bottom, every square a button. Plain numbers, no
// three.js or DOM, so it can be tested on its own.

import { pathOf } from './push.ts';

/** The largest square on the flat board, px: a PC's flat board stays a board, not a wall. */
export const MAX_SQUARE = 76;

/**
 * The 64 squares in the order the flat board draws them, top row first, left
 * to right: the person's side at the bottom, as in 3D (a1 is 0, h8 is 63).
 */
export function displayOrder(personWhite: boolean): number[] {
  const order: number[] = [];
  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 8; col++) {
      order.push(personWhite ? (7 - row) * 8 + col : row * 8 + (7 - col));
    }
  }
  return order;
}

/** A dark square, the only kind a piece stands on (the 3D board's colouring). */
export const isDark = (square: number): boolean => (Math.floor(square / 8) + (square % 8)) % 2 === 0;

/** A square's side, px, for a board in a `width` x `height` box. */
export function squareSize(width: number, height: number): number {
  return Math.max(24, Math.floor(Math.min(MAX_SQUARE, width / 8, height / 8)));
}

/** The squares the person can start a move from. */
export function movable(legal: string[]): Set<number> {
  return new Set(legal.map((m) => pathOf(m)[0]));
}

/** Where the piece on `from` can end its move. */
export function targets(legal: string[], from: number | null): Set<number> {
  if (from === null) return new Set();
  return new Set(legal.filter((m) => pathOf(m)[0] === from).map((m) => pathOf(m).at(-1)!));
}

/** The move from `from` to `to`; the longest capture when several lines end there. */
export function chooseMove(legal: string[], from: number, to: number): string | undefined {
  const options = legal.filter((m) => pathOf(m)[0] === from && pathOf(m).at(-1) === to);
  return options.sort((a, b) => pathOf(b).length - pathOf(a).length)[0];
}

/**
 * Pieces left on each side, the person's first: the numbers she is told
 * ("Pieces left: white N, black M"), for the «who is winning» bar.
 */
export function piecesLeft(squares: string[], personWhite: boolean): { mine: number; theirs: number } {
  let white = 0;
  let black = 0;
  for (const code of squares) {
    if (code === 'w' || code === 'W') white += 1;
    else if (code === 'b' || code === 'B') black += 1;
  }
  return personWhite ? { mine: white, theirs: black } : { mine: black, theirs: white };
}

/** The squares the last move stood on, for a light mark on the flat board. */
export function lastMoveSquares(moves: { uci: string }[]): Set<number> {
  const last = moves.at(-1);
  return new Set(last ? pathOf(last.uci) : []);
}
