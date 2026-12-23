// What the panels around the board say about the game: the move list, the
// pieces each side has taken and who is ahead in material. Plain data, no
// DOM, so it can be tested on its own.

export interface RecordedMove {
  san: string;
  by: 'her' | 'you';
  took?: string;
}

const VALUE: Record<string, number> = { p: 1, n: 3, b: 3, r: 5, q: 9 };

/** One move in the list: `Nf3` is the knight's picture and `f3`; `number` starts white's move. */
export interface ListedMove {
  number: number | null;
  /** The piece's lower-case code, '' for a pawn and for castling. */
  piece: string;
  rest: string;
  san: string;
}

export function listMoves(moves: RecordedMove[]): ListedMove[] {
  return moves.map(({ san }, i) => {
    const piece = /^[KQRBN]/.test(san) ? san[0].toLowerCase() : '';
    return { number: i % 2 === 0 ? i / 2 + 1 : null, piece, rest: piece ? san.slice(1) : san, san };
  });
}

/** The pieces this side has taken, the strongest first, as codes in the colour of the side that lost them. */
export function takenBy(moves: RecordedMove[], by: 'her' | 'you', takerWhite: boolean): string[] {
  return moves
    .filter((move) => move.by === by && move.took)
    .map((move) => (takerWhite ? move.took!.toLowerCase() : move.took!.toUpperCase()))
    .sort((a, b) => VALUE[b.toLowerCase()] - VALUE[a.toLowerCase()]);
}

/** How many points of pieces white has more than black; below 0 when black is ahead. */
export function materialLead(squares: string[]): number {
  return squares.reduce((sum, code) => sum + (VALUE[code.toLowerCase()] ?? 0) * (code === code.toUpperCase() ? 1 : -1), 0);
}
