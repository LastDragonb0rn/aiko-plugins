/**
 * The state every table game answers with (`aiko.sdk.TableGame`), and the
 * rules of the screen that do not depend on the game.
 */
import { CHARACTER_NAMES } from './words.ts';

export interface Seat {
  id: string;
  name: string;
  kind: 'person' | 'companion';
  by: string;
  body: boolean;
  gender: string;
}

/**
 * A seat's name as the page shows it. Core names a person who gave no name
 * "Host" or "Guest" in English; those two are shown in the page's language
 * (bug, tablet run 2026-12-19: «Host (ви)» in the Ukrainian UI). A
 * companion's name is her own name and is never translated.
 */
export function seatName(seat: Seat, text: (key: string) => string): string {
  if (seat.kind === 'person') return seat.name === 'Host' || seat.name === 'Guest' ? text(seat.name) : seat.name;
  // A built-in character reads as in the app: «Джарвіс» in a Ukrainian UI (N4).
  return CHARACTER_NAMES.includes(seat.name) ? text(seat.name) : seat.name;
}

export interface TableState {
  game: string;
  version: number;
  me: string;
  mine: string[];
  seats: Seat[];
  playing: boolean;
  /** The caller may end this game half-way (the host; absent on an older Core). */
  can_end?: boolean;
  view: Record<string, any>;
  waiting: string[];
  legal: Record<string, Record<string, any>>;
  error?: string;
  /** The engine made her last move because her brain was out (SDK 1.24). */
  engine_moved?: boolean;
  /** The owner's games against her in this game (SDK 1.26); null on an older Core. */
  score?: { owner: number; her: number; draws: number } | null;
}

/** The seats in play order, turned so the caller's own seat comes first (drawn nearest). */
export function aroundMe(seats: Seat[], me: string): Seat[] {
  const at = seats.findIndex((s) => s.id === me);
  if (at <= 0) return seats.slice();
  return [...seats.slice(at), ...seats.slice(0, at)];
}

/** Where each seat stands around a round table, radians from the near side. */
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

/** The seat of the companion this page brought, if any. */
export function myCompanion(state: TableState): string {
  return state.mine.find((s) => s.endsWith(':companion')) ?? '';
}

/**
 * The lobby's score line, before and after a game (aisuka D188, ratings
 * variant A): «You 3 : 2 Aiko», the draws after it. Only the owner's page
 * shows it, and only once a game against her has been kept.
 */
export function scoreLine(state: TableState, text: (key: string, values?: Record<string, string | number>) => string): string {
  const score = state.score;
  if (state.me !== 'owner' || !score || score.owner + score.her + score.draws === 0) return '';
  const her = state.seats.find((s) => s.id === 'her');
  const line = her
    ? text('You {mine} : {theirs} {name}', { mine: score.owner, theirs: score.her, name: seatName(her, text) })
    : text('Score {mine} : {theirs}', { mine: score.owner, theirs: score.her });
  return score.draws ? `${line} · ${text('draws: {n}', { n: score.draws })}` : line;
}
