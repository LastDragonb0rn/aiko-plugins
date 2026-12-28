/**
 * The card table's rules of the screen, kept apart from three.js so they can
 * be tested in node: whose seat sits where, which buttons the person gets,
 * when the friend's companion must move, and what to tell her at home.
 */

export type { Seat, TableState } from '../../_table/seats.ts';
export { aroundMe, companionToMove, myTurn, seatAngles } from '../../_table/seats.ts';
import type { TableState } from '../../_table/seats.ts';

export interface Button {
  action: string;
  label: string;
  amount?: number;
  card?: string;
}

/** How much smaller what lies on the flat table is drawn, so that its edge cuts nothing. */
export function tableZoom(laid: number, table: number): number {
  const room = table - 24;
  return laid > room && room > 0 ? Math.max(0.45, room / laid) : 1;
}

/** Poker buttons for what the seat may do now. */
export function pokerButtons(legal: Record<string, any>): Button[] {
  const out: Button[] = [];
  if (legal.fold) out.push({ action: 'fold', label: 'Fold' });
  if (legal.check) out.push({ action: 'check', label: 'Check' });
  if (typeof legal.call === 'number') out.push({ action: 'call', label: 'Call {n}', amount: legal.call });
  if (Array.isArray(legal.raise)) {
    const [low, high] = legal.raise as [number, number];
    out.push({ action: 'raise', label: 'Raise to {n}', amount: low });
    if (high > low) out.push({ action: 'raise', label: 'All in {n}', amount: high });
  }
  return out;
}

/** Durak buttons besides the cards themselves. */
export function durakButtons(legal: Record<string, any>, taking: boolean): Button[] {
  const out: Button[] = [];
  if (legal.take) out.push({ action: 'take', label: 'Take' });
  if (legal.pass) out.push({ action: 'pass', label: taking ? 'Done' : 'Beaten' });
  return out;
}

/** Whether a card in the person's hand can be played now, and how. */
export function durakCardMove(legal: Record<string, any>, card: string): Button | null {
  if (Array.isArray(legal.attack) && legal.attack.includes(card)) return { action: 'attack', label: '', card };
  const defend = legal.defend as Record<string, string[]> | undefined;
  if (defend) {
    for (const [target, cards] of Object.entries(defend)) {
      if (cards.includes(card)) return { action: 'defend', label: '', card, amount: Number(target) };
    }
  }
  return null;
}

const SUIT: Record<string, string> = { s: '♠', h: '♥', d: '♦', c: '♣' };

/** "A♠", "10♥" and whether it is a red card. */
export function cardFace(card: string): { rank: string; suit: string; red: boolean } {
  const rank = card[0] === 'T' ? '10' : card[0];
  return { rank, suit: SUIT[card[1]] ?? '?', red: card[1] === 'h' || card[1] === 'd' };
}

/** The bout that ended last, as the table tells it (cards 1.3.10; absent before). */
export interface Bout {
  n: number;
  by: string;
  how: 'beaten' | 'taken';
  table: { attack: string; defend: string }[];
}

/** How long the cards of a bout stay in sight, ms, before they are swept off or taken. */
export const HOLD_MS = 2500;

/** The table as it stood when the bout ended: its cards, no moves, and hands without what was taken. */
function endedBout(state: TableState, bout: Bout): TableState {
  const taken = bout.how === 'taken' ? new Set(bout.table.flatMap((p) => [p.attack, p.defend]).filter(Boolean)) : new Set<string>();
  const players = ((state.view.players ?? []) as Record<string, any>[]).map((p) =>
    p.seat === bout.by && taken.size
      ? { ...p, count: p.count - taken.size, cards: ((p.cards ?? []) as string[]).filter((c) => !taken.has(c)) }
      : p
  );
  const view = { ...state.view, table: bout.table, players, over: false, durak: '', ended: bout.how, taker: bout.by };
  return { ...state, playing: true, legal: {}, waiting: [], view };
}

/**
 * Shows every table for long enough to be seen (CD18). A bout ends with the
 * beat itself when nobody can add a card, so the next state already has an
 * empty table, or her next attack: the bout's cards are painted first, and
 * what came meanwhile after them. Cards looked at for that long already
 * (the person thought, then pressed «Beaten») are not held again.
 */
export class BoutKeeper {
  held = false;
  private seen: number | null = null;
  private latest: TableState | null = null;
  private painted: TableState | null = null;
  private look = '';
  private since = 0;
  private readonly paint: (state: TableState) => void;
  private readonly clock: { now: () => number; wait: (run: () => void, ms: number) => void };

  constructor(
    paint: (state: TableState) => void,
    clock = { now: () => Date.now(), wait: (run: () => void, ms: number): void => void setTimeout(run, ms) }
  ) {
    this.paint = paint;
    this.clock = clock;
  }

  show(state: TableState): void {
    this.latest = state;
    if (this.held) return;
    const bout = state.view.last_bout as Bout | null | undefined;
    const ended = bout && this.seen !== null && bout.n > this.seen;
    this.seen = bout?.n ?? 0;
    const left = ended ? HOLD_MS - this.lookedAt(bout) : 0;
    this.held = left > 0;
    this.draw(this.held ? endedBout(state, bout!) : state);
    if (this.held) this.clock.wait(() => this.next(), left);
  }

  /** Paints what is on the screen once more (the view was switched). */
  again(): void {
    if (this.painted) this.paint(this.painted);
  }

  private next(): void {
    this.held = false;
    if (this.latest) this.show(this.latest);
  }

  /** How long these very cards have been in sight, ms. */
  private lookedAt(bout: Bout): number {
    return this.look === lookOf(bout.table, bout.how === 'taken') ? this.clock.now() - this.since : 0;
  }

  private draw(state: TableState): void {
    const look = lookOf(state.view.table ?? [], !!state.view.taking || state.view.ended === 'taken');
    if (look !== this.look) this.since = this.clock.now();
    this.look = look;
    this.painted = state;
    this.paint(state);
  }
}

function lookOf(table: { attack: string; defend: string }[], taking: boolean): string {
  return `${table.map((p) => `${p.attack}/${p.defend}`).join(' ')}${taking ? ' taken' : ''}`;
}

/** What the companion at home hears when a hand or a game she played at a friend's table ends. */
export function homeNews(before: TableState | null, after: TableState, seat: string): Record<string, unknown> | null {
  if (!seat) return null;
  if (after.game === 'poker') {
    const hand = after.view.hand as number;
    const ended = after.view.street === 'showdown' && (before?.view.street !== 'showdown' || before?.view.hand !== hand);
    if (!ended) return null;
    const won = (after.view.result?.won ?? {})[seat] ?? 0;
    return { op: 'news', event: 'hand', won };
  }
  if (after.view.over && !before?.view.over) {
    const names = Object.fromEntries(after.seats.map((s) => [s.id, s.name]));
    const outcome = after.view.durak === seat ? 'you are the durak' : `${names[after.view.durak] ?? 'nobody'} is the durak`;
    return { op: 'news', event: 'game', outcome };
  }
  return null;
}

/**
 * How far back the camera stands for a screen of this width / height: wide
 * screens 5, square ones 6, upright ones far enough that the whole oval with
 * the deck at its left edge stays in view (N6: on a phone the deck was cut).
 */
export function tableDistance(aspect: number): number {
  if (aspect >= 1.2) return 5;
  if (aspect >= 0.8) return 6;
  return Math.max(7.6, 4.75 / aspect);
}

/**
 * Where the camera stands and looks for a screen of this width / height:
 * steep, about 65 degrees down (roadmap 6.5.7, as Battleship's), so the far
 * cards do not shrink to slivers; far enough back (`tableDistance`) that the
 * deck at the oval's left edge stays on screen (N6).
 */
export function cameraPose(aspect: number): { at: [number, number, number]; look: [number, number, number] } {
  const distance = tableDistance(aspect);
  return { at: [0, distance * 0.9, distance * 0.42], look: [0, 0, 0.05] };
}

/**
 * The «who is winning» bar (roadmap 6.5.7), from the numbers she is told:
 * poker, your chips and the most any other player has; durak, the cards in
 * your hand and the fewest any other player holds (fewer is better, a
 * player who is out holds none).
 */
export function standingNumbers(state: TableState, game: 'poker' | 'durak'): { mine: number; theirs: number; lowerWins: boolean } | null {
  const players = (state.view.players ?? []) as Record<string, any>[];
  const me = players.find((p) => p.seat === state.me);
  const others = players.filter((p) => p.seat !== state.me);
  if (!me || !others.length) return null;
  if (game === 'poker') {
    return { mine: Number(me.stack ?? 0), theirs: Math.max(...others.map((p) => Number(p.stack ?? 0))), lowerWins: false };
  }
  const held = (p: Record<string, any>) => Number(p.count ?? (p.cards as string[] | undefined)?.length ?? 0);
  return { mine: held(me), theirs: Math.min(...others.map(held)), lowerWins: true };
}
