// The flat chess board (roadmap 6.5.7): the board seen from above, the
// person's side at the bottom, every square a button. Plain numbers, no
// three.js or DOM, so it can be tested on its own.
import { SHAPES } from './shapes.ts';

/** The largest square on the flat board, px: a PC's flat board stays a board, not a wall. */
export const MAX_SQUARE = 96;

/** `e4` -> 28 (a1 is 0, h8 is 63). */
export const squareOf = (name: string): number => name.charCodeAt(0) - 97 + (Number(name[1]) - 1) * 8;

/** 28 -> `e4`. */
export const nameOf = (square: number): string => String.fromCharCode(97 + (square % 8)) + String(Math.floor(square / 8) + 1);

/**
 * The 64 squares in the order the flat board draws them, top row first, left
 * to right: the person's side at the bottom, as in 3D.
 */
export function displayOrder(personWhite: boolean): number[] {
  const order: number[] = [];
  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 8; col++) order.push(personWhite ? (7 - row) * 8 + col : row * 8 + (7 - col));
  }
  return order;
}

/** a1 is a dark square. */
export const isDark = (square: number): boolean => (Math.floor(square / 8) + (square % 8)) % 2 === 0;

/** A square's side, px, for a board in a `width` x `height` box (45 on a 390 px phone). */
export function squareSize(width: number, height: number): number {
  return Math.max(24, Math.floor(Math.min(MAX_SQUARE, width / 8, height / 8)));
}

/** The squares the person can move a piece from. */
export function movable(legal: string[]): Set<number> {
  return new Set(legal.map((m) => squareOf(m.slice(0, 2))));
}

/** Where the piece on `from` can go. */
export function targets(legal: string[], from: number | null): Set<number> {
  if (from === null) return new Set();
  const start = nameOf(from);
  return new Set(legal.filter((m) => m.startsWith(start)).map((m) => squareOf(m.slice(2, 4))));
}

/** The move from `from` to `to`; a pawn reaching the last rank becomes a queen, as on the 3D board. */
export function chooseMove(legal: string[], from: number, to: number): string | undefined {
  const options = legal.filter((m) => m.startsWith(nameOf(from) + nameOf(to)));
  return options.find((m) => m.length === 4 || m.endsWith('q'));
}

/** A piece as an SVG, white or black; empty for no piece. */
export function pieceSvg(code: string): string {
  const shape = SHAPES[code];
  if (!shape) return '';
  return `<svg viewBox="0 0 45 45" aria-hidden="true" class="${isWhitePiece(code) ? 'w' : 'b'}">${shape}</svg>`;
}

/** White's piece: an upper-case code. */
export const isWhitePiece = (code: string): boolean => code !== '' && code === code.toUpperCase();

/**
 * The person's and her chance of winning, percent, from white's chance the
 * engine gives (`white_share`), for the bar and the players' rows.
 */
export function shares(whiteShare: number, personWhite: boolean): { mine: number; theirs: number } {
  const white = Math.round(Math.min(100, Math.max(0, whiteShare)));
  return personWhite ? { mine: white, theirs: 100 - white } : { mine: 100 - white, theirs: white };
}

/** The last move's two squares, for a light mark on the flat board. */
export function lastMoveSquares(moves: { uci: string }[]): Set<number> {
  const last = moves.at(-1);
  return last && last.uci.length >= 4 ? new Set([squareOf(last.uci.slice(0, 2)), squareOf(last.uci.slice(2, 4))]) : new Set();
}
