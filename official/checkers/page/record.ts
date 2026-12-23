// What the panels around the checkers board say about the game (the chess 2.0
// look, roadmap 6.3.24): the numbered move list and the pieces each side has
// taken. Plain data, no DOM, so it can be tested on its own.

export interface RecordedMove {
  san: string;
  by: 'her' | 'you';
  took?: string[];
}

/** One move in the list; `number` starts white's move. */
export interface ListedMove {
  number: number | null;
  san: string;
}

export function listMoves(moves: RecordedMove[]): ListedMove[] {
  return moves.map(({ san }, i) => ({ number: i % 2 === 0 ? i / 2 + 1 : null, san }));
}

/** How many pieces this side has taken from the other. */
export function takenBy(moves: RecordedMove[], by: 'her' | 'you'): number {
  return moves.reduce((sum, move) => sum + (move.by === by ? (move.took?.length ?? 0) : 0), 0);
}
