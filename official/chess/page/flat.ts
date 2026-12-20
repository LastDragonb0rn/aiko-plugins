// The flat chess board (roadmap 6.5.7): the board seen from above, the
// person's side at the bottom, every square a button. Plain numbers, no
// three.js or DOM, so it can be tested on its own.

/** The largest square on the flat board, px: a PC's flat board stays a board, not a wall. */
export const MAX_SQUARE = 76;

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

/**
 * The pieces' shapes on a 100 x 100 field, drawn as SVG: the chess glyphs of
 * the fonts differ (one font's black king is hollow), a shape does not.
 */
const SHAPES: Record<string, string> = {
  p: '<circle cx="50" cy="30" r="12"/><path d="M38 47h24l-3 6c6 8 9 18 10 27H31c1-9 4-19 10-27z"/>',
  r: '<path d="M28 16h10v8h7v-8h10v8h7v-8h10v20l-6 6v32H34V42l-6-6z"/><path d="M34 42h32" fill="none"/>',
  b: '<circle cx="50" cy="12" r="6"/><path d="M50 18c12 9 18 20 15 32-2 5-6 7-15 7s-13-2-15-7c-3-12 3-23 15-32z"/><path d="M42 57h16l8 23H34z"/><path d="M50 30v14M43 37h14" fill="none"/>',
  n: '<path d="M32 80h40c1-20-2-38-10-50-5-8-11-12-16-13l-3-8-5 10c-9 5-16 14-19 24l6 6 9-6c4 1 8-1 11-4-1 14-9 23-13 41z"/><circle cx="42" cy="30" r="2.5" class="eye"/>',
  q: '<circle cx="20" cy="26" r="5"/><circle cx="36" cy="18" r="5"/><circle cx="50" cy="14" r="5"/><circle cx="64" cy="18" r="5"/><circle cx="80" cy="26" r="5"/><path d="M22 30l8 34h40l8-34-14 20-6-28-8 28-8-28-6 28z"/><path d="M28 64h44l2 16H26z"/>',
  k: '<path d="M46 6h8v8h8v8h-8v10h-8V22h-8v-8h8z"/><path d="M50 34c-14 0-24 8-24 20 0 8 4 14 6 22h36c2-8 6-14 6-22 0-12-10-20-24-20z"/><path d="M30 80h40" fill="none"/>',
};

/** A piece as an SVG, white or black; empty for no piece. */
export function pieceSvg(code: string): string {
  const shape = SHAPES[code.toLowerCase()];
  if (!shape) return '';
  return `<svg viewBox="0 0 100 100" aria-hidden="true" class="${isWhitePiece(code) ? 'w' : 'b'}">${shape}</svg>`;
}

/** White's piece: an upper-case code. */
export const isWhitePiece = (code: string): boolean => code !== '' && code === code.toUpperCase();

/**
 * The person's and her chance of winning, percent, from white's chance the
 * engine gives (`white_share`): the numbers of the side bar, for the thin
 * bar under the hint on the flat view.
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
