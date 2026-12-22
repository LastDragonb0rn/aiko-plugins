/**
 * The «2D / 3D» switch and the «who is winning» bar every table game can use
 * (roadmap 6.5.7). Small cells far away on a 3D table were almost impossible
 * to hit on a phone (owner, 2026-12-20), so a phone held upright starts on
 * the flat view, seen from above; a tablet and a PC start in 3D. The choice
 * is kept per device under `aiko.<game>.view`.
 */
import { keep, recall } from './store.ts';
import type { Words } from './words.ts';

export type ViewMode = 'flat' | '3d';

/** The widest screen, in CSS px, that counts as a phone when held upright. */
export const PHONE_WIDTH = 600;

/** The view a device starts on: flat on a narrow upright screen (a phone), 3D elsewhere. */
export function defaultView(width: number, height: number): ViewMode {
  return width <= PHONE_WIDTH && height > width ? 'flat' : '3d';
}

const viewKey = (game: string) => `aiko.${game}.view`;

/** The view this device chose for `game`, else its default. */
export function chosenView(game: string, width: number, height: number): ViewMode {
  const kept = recall(viewKey(game));
  return kept === 'flat' || kept === '3d' ? kept : defaultView(width, height);
}

/** The other view, kept for this device. */
export function switchView(game: string, now: ViewMode): ViewMode {
  const next: ViewMode = now === 'flat' ? '3d' : 'flat';
  keep(viewKey(game), next);
  return next;
}

/**
 * The share of the bar that is the viewer's side, 0..1, from what is left on
 * each side (Battleship: decks not hit). Even when both are 0.
 */
export function leadShare(mine: number, theirs: number): number {
  const total = Math.max(0, mine) + Math.max(0, theirs);
  return total > 0 ? Math.max(0, mine) / total : 0.5;
}

/** The switch's own words; a page spreads them into its `makeText` words. */
export const VIEW_WORDS: Words = {
  'Show flat, from above': { uk: 'Показати пласко, згори', ru: 'Показать плоско, сверху', es: 'Ver en plano, desde arriba', ja: '上から平面で表示' },
  // The pinned 3D board of Chess and Checkers (`chess/page/pin.ts`).
  'Turn the board': { uk: 'Повернути дошку', ru: 'Повернуть доску', es: 'Girar el tablero', ja: '盤を回す' },
  'Pin this view': { uk: 'Закріпити вигляд', ru: 'Закрепить вид', es: 'Fijar esta vista', ja: 'この向きで固定' },
  'Show in 3D': { uk: 'Показати в 3D', ru: 'Показать в 3D', es: 'Ver en 3D', ja: '3Dで表示' },
};

/** The switch: «2D / 3D» with the current one marked; `title` says what a press does. */
export function drawViewButton(button: HTMLElement, mode: ViewMode, text: (key: string) => string): void {
  button.innerHTML = `<span${mode === 'flat' ? ' class="on"' : ''}>2D</span> / <span${mode === '3d' ? ' class="on"' : ''}>3D</span>`;
  button.title = text(mode === 'flat' ? 'Show in 3D' : 'Show flat, from above');
  button.setAttribute('aria-label', button.title);
  button.dataset.mode = mode;
}

/**
 * The thin bar: the viewer's side fills from the left, with its number at
 * the left end and the other side's at the right. `label` is said to a
 * screen reader and shown on hover. `lowerWins` for numbers where less is
 * better (backgammon's pips left to go): the bar then fills by the other
 * side's number, so the side ahead still has the longer part.
 */
export function drawLead(bar: HTMLElement, mine: number, theirs: number, label: string, lowerWins = false): void {
  const share = lowerWins ? leadShare(theirs, mine) : leadShare(mine, theirs);
  bar.innerHTML = '';
  const left = document.createElement('b');
  left.textContent = String(mine);
  const track = document.createElement('span');
  track.className = 'track';
  const fill = document.createElement('i');
  fill.style.width = `${(share * 100).toFixed(1)}%`;
  track.append(fill);
  const right = document.createElement('b');
  right.textContent = String(theirs);
  bar.append(left, track, right);
  bar.title = label;
  bar.setAttribute('aria-label', label);
  bar.setAttribute('role', 'img');
}
