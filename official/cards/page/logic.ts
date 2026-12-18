/**
 * The card table's rules of the screen, kept apart from three.js so they can
 * be tested in node: whose seat sits where, which buttons the person gets,
 * when the friend's companion must move, and what to tell her at home.
 */

export interface Seat {
  id: string;
  name: string;
  kind: 'person' | 'companion';
  by: string;
  body: boolean;
  gender: string;
}

export interface TableState {
  game: 'poker' | 'durak';
  version: number;
  me: string;
  mine: string[];
  seats: Seat[];
  playing: boolean;
  view: Record<string, any>;
  waiting: string[];
  legal: Record<string, Record<string, any>>;
  error?: string;
}

/** The seats in play order, turned so the caller's own seat comes first (drawn nearest). */
export function aroundMe(seats: Seat[], me: string): Seat[] {
  const at = seats.findIndex((s) => s.id === me);
  if (at <= 0) return seats.slice();
  return [...seats.slice(at), ...seats.slice(0, at)];
}

/** Where each seat stands around an oval table, radians from the near side. */
export function seatAngles(count: number): number[] {
  return Array.from({ length: count }, (_, i) => (i / Math.max(1, count)) * Math.PI * 2);
}

/** A friend's companion that this page plays, when the game waits on her. */
export function companionToMove(state: TableState): string {
  if (!state.playing) return '';
  for (const seat of state.mine) {
    if (seat.endsWith(':companion') && state.waiting.includes(seat) && state.legal[seat]) return seat;
  }
  return '';
}

/** The person's own seat when the game waits on it. */
export function myTurn(state: TableState): string {
  return state.playing && state.waiting.includes(state.me) && state.legal[state.me] ? state.me : '';
}

export interface Button {
  action: string;
  label: string;
  amount?: number;
  card?: string;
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
