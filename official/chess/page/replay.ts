// Shows the game's moves on the board one after another, in order, never
// skipping one: the board's state comes in from the plugin at any time (the
// answer to a move, the 1.5 s poll), often while a move is still being
// carried across. Kept free of three.js so it can be tested on its own.

export interface ReplayState<M> {
  moves: M[];
  squares: string[];
  /** A new game, or the sides swapped: set the board, animate nothing. */
  fresh: boolean;
}

export interface ReplayHooks<M> {
  /** Play one move on the board (walk, carry, set down). */
  animate: (move: M) => Promise<void>;
  /** Put every piece where the game has it. */
  setBoard: (squares: string[]) => void;
}

export class Replay<M> {
  /** How many of the game's moves are on the board. */
  shown = 0;
  private latest: ReplayState<M> | null = null;
  private running: Promise<void> | null = null;
  private issued = 0;
  private accepted = 0;
  private readonly hooks: ReplayHooks<M>;

  constructor(hooks: ReplayHooks<M>) {
    this.hooks = hooks;
  }

  /** Whether a move is being shown right now. */
  get busy(): boolean {
    return this.running !== null;
  }

  /** A number for a request about to be sent; answers older than the newest one applied are dropped. */
  ticket(): number {
    this.issued += 1;
    return this.issued;
  }

  /** Show the board as it is, with nothing to animate. */
  reset(state: ReplayState<M>): void {
    this.latest = state;
    this.shown = state.moves.length;
    this.hooks.setBoard(state.squares);
  }

  /**
   * Take a state from the plugin. New moves are animated in order; a state
   * that comes in while one is shown joins the queue, and the board is set
   * only from the state whose moves have all been shown.
   */
  apply(state: ReplayState<M>, ticket = this.ticket()): Promise<void> {
    if (ticket < this.accepted) return this.idle();
    this.accepted = ticket;
    if (state.fresh || state.moves.length < this.shown) {
      this.reset(state);
      return this.idle();
    }
    this.latest = state;
    if (!this.running && state.moves.length > this.shown) {
      this.running = this.drain().finally(() => {
        this.running = null;
      });
    }
    return this.idle();
  }

  /** Resolves once nothing is being shown. */
  idle(): Promise<void> {
    return this.running ?? Promise.resolve();
  }

  private async drain(): Promise<void> {
    while (this.latest && this.latest.moves.length > this.shown) {
      await this.hooks.animate(this.latest.moves[this.shown]);
      this.shown += 1;
    }
    // Castling, en passant and promotion: the board as the game has it.
    if (this.latest) this.hooks.setBoard(this.latest.squares);
  }
}
