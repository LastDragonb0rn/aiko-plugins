/** Dominoes' rules of the screen, apart from three.js so node can test them. */
import type { TableState } from '../../_table/seats.ts';

export type Tile = [number, number];

/** A tile laid on the table: centre (x, z) in tile widths, turned `rot` around y, numbers from its -x half to its +x half. */
export interface Laid {
  tile: Tile;
  x: number;
  z: number;
  rot: number;
  index: number;
}

/** How far an arm may run from the opening tile before it turns, in tile widths. */
export const REACH = 6.5;

/**
 * Lay the line like on a real table: the opening tile in the middle, the
 * right arm running right and turning down at the edge, the left arm
 * running left and turning up; doubles across the line.
 */
export function layout(chain: Tile[], origin: number): { laid: Laid[]; ends: { left: [number, number]; right: [number, number] } } {
  const laid: Laid[] = [];
  if (!chain.length) return { laid, ends: { left: [0, 0], right: [0, 0] } };
  const first = chain[origin];
  const double = first[0] === first[1];
  laid.push({ tile: first, x: 0, z: 0, rot: double ? Math.PI / 2 : 0, index: origin });
  const half = double ? 0.5 : 1;
  const right = arm(chain.slice(origin + 1).map((t, k) => ({ tile: t, index: origin + 1 + k })), half, 1);
  const left = arm(
    chain
      .slice(0, origin)
      .map((t, k) => ({ tile: [t[1], t[0]] as Tile, index: k }))
      .reverse(),
    half,
    -1
  );
  laid.push(...right.laid, ...left.laid);
  return { laid, ends: { left: left.next, right: right.next } };
}

function arm(tiles: { tile: Tile; index: number }[], half: number, side: 1 | -1) {
  const laid: Laid[] = [];
  let dir = side; // along x
  let x = side * half; // where the line ends now
  let z = 0;
  const down = side; // the right arm turns towards the person, the left away
  let wide = half === 0.5; // the tile before stands across the line, one unit each way
  for (const { tile, index } of tiles) {
    const double = tile[0] === tile[1];
    const len = double ? 1 : 2;
    if (Math.abs(x + dir * len) > REACH) {
      // The corner: this tile runs along z, then the line comes back.
      const step = wide ? 2 : 1.5;
      laid.push({ tile, x: x - dir * 0.5, z: z + down * step, rot: -down * (Math.PI / 2), index });
      z += down * (step + 0.5);
      wide = false;
      x -= dir;
      dir = -dir as 1 | -1;
      continue;
    }
    laid.push({ tile, x: x + (dir * len) / 2, z, rot: (dir === 1 ? 0 : Math.PI) + (double ? Math.PI / 2 : 0), index });
    wide = double;
    x += dir * len;
  }
  return { laid, next: [x + dir * 1, z] as [number, number] };
}

export function places(state: TableState): { tile: Tile; end: 'left' | 'right' }[] {
  return (state.legal[state.me]?.place ?? []) as { tile: Tile; end: 'left' | 'right' }[];
}

/** The ends this tile may go on. */
export function endsFor(state: TableState, tile: Tile): ('left' | 'right')[] {
  return places(state)
    .filter((p) => p.tile[0] === tile[0] && p.tile[1] === tile[1])
    .map((p) => p.end);
}

/** The move new since the last state drawn, to animate. */
export function newMove(before: TableState | null, after: TableState): Record<string, any> | null {
  const last = after.view.last as Record<string, any> | undefined;
  if (!before || !last?.n) return null;
  const was = before.view.last as Record<string, any> | undefined;
  return was?.n === last.n && before.view.order?.join() === after.view.order?.join() ? null : last;
}

/** What the friend's companion hears at home when a round ends. */
export function homeNews(before: TableState | null, after: TableState, seat: string): Record<string, unknown> | null {
  if (!seat || !after.view.over || before?.view.over) return null;
  const winners = (after.view.winners ?? []) as string[];
  if (!(after.view.order ?? []).includes(seat)) return null;
  const outcome = winners.includes(seat) ? (winners.length > 1 ? 'you shared the win' : `you won ${after.view.points} points`) : 'you lost';
  return { op: 'news', event: 'game', outcome: `${outcome}, ${after.view.how === 'out' ? 'someone went out' : 'nobody could move'}` };
}

/** Where the pips of a number sit on a 3x3 grid (0 is the top left, 8 the bottom right). */
export const PIPS: number[][] = [[], [4], [0, 8], [0, 4, 8], [0, 2, 6, 8], [0, 2, 4, 6, 8], [0, 2, 3, 5, 6, 8]];

// ---- the flat view and the «who is winning» bar (roadmap 6.5.7) ----------------------

/**
 * Tiles left in each hand: yours, and the fewest any other player holds (the
 * one closest to going out). Fewer is better. The counts she is told.
 */
export function standingNumbers(state: TableState): { mine: number; theirs: number } | null {
  const counts = state.view.counts as Record<string, number> | undefined;
  if (!counts || counts[state.me] === undefined) return null;
  const others = Object.entries(counts).filter(([id]) => id !== state.me).map(([, n]) => n);
  if (!others.length) return null;
  return { mine: counts[state.me], theirs: Math.min(...others) };
}

/**
 * The line seen from above in a `width` x `height` box: how many px one
 * tile unit (half a tile) takes, and the line's middle in tile units. A tile
 * is two units by one; a unit never grows past `max` px.
 */
export function flatFit(laid: Laid[], width: number, height: number, max = 44): { unit: number; cx: number; cz: number } {
  let minX = -1, maxX = 1, minZ = -1, maxZ = 1;
  for (const l of laid) {
    minX = Math.min(minX, l.x - 1.5);
    maxX = Math.max(maxX, l.x + 1.5);
    minZ = Math.min(minZ, l.z - 1.5);
    maxZ = Math.max(maxZ, l.z + 1.5);
  }
  const unit = Math.max(8, Math.min(max, width / (maxX - minX), height / (maxZ - minZ)));
  return { unit, cx: (minX + maxX) / 2, cz: (minZ + maxZ) / 2 };
}
