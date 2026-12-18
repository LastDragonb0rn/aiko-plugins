// What the players carry for one move: the piece, and in castling the rook
// after it, so the board never waits for the next move to put the rook in
// place (NZ, 2026-12-18). Kept free of three.js so it can be
// tested on its own.

export interface Leg {
  from: number;
  to: number;
  /** The square of the piece this leg takes, if any (en passant: beside it). */
  taken: number | null;
}

const squareOf = (name: string) => name.charCodeAt(0) - 97 + (Number(name[1]) - 1) * 8;

/** The legs of a move given in UCI (`e1g1`), on the board before it. */
export function legsOf(uci: string, squares: string[]): Leg[] {
  const from = squareOf(uci.slice(0, 2));
  const to = squareOf(uci.slice(2, 4));
  const piece = (squares[from] ?? '').toUpperCase();
  const fileStep = (to % 8) - (from % 8);
  let taken: number | null = squares[to] ? to : null;
  // En passant: a pawn steps aside onto an empty square and takes the pawn it passed.
  if (piece === 'P' && fileStep !== 0 && !squares[to]) {
    const beside = (Math.floor(from / 8)) * 8 + (to % 8);
    if (squares[beside]) taken = beside;
  }
  const legs: Leg[] = [{ from, to, taken }];
  if (piece === 'K' && Math.abs(fileStep) === 2) {
    const rank = Math.floor(from / 8) * 8;
    legs.push(fileStep > 0 ? { from: rank + 7, to: rank + 5, taken: null } : { from: rank, to: rank + 3, taken: null });
  }
  return legs;
}
