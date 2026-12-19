/**
 * Who is winning (roadmap 6.5.4): the bar at the board's left edge.
 *
 * The plugin sends white's chance of winning (0-100, `white_share`) from its
 * engine; the bar fills with white from the white side of the board, so it
 * turns over when the person plays black. The label names the side ahead
 * and its chance ("White 64%"), so nobody has to guess whose number it is.
 */

type Words = (key: string, values?: Record<string, string>) => string;

/** The label over the bar: the leading side and its chance, "=" when even. */
export function barLabel(whiteShare: number, text: Words): string {
  const lead = Math.max(whiteShare, 100 - whiteShare);
  if (lead <= 52) return '=';
  return text(whiteShare > 50 ? 'White {n}%' : 'Black {n}%', { n: String(lead) });
}

/** The bar's white part, in percent of its height, kept visible at both ends. */
export function whiteFill(whiteShare: number): number {
  return Math.min(97, Math.max(3, whiteShare));
}

export interface BarView {
  bar: HTMLElement;
  fill: HTMLElement;
  label: HTMLElement;
}

/** Show `whiteShare` (null hides the bar); `personWhite` puts white at the bottom. */
export function showBar(
  view: BarView,
  whiteShare: number | null | undefined,
  personWhite: boolean,
  title: string,
  text: Words,
): void {
  const on = typeof whiteShare === 'number';
  view.bar.hidden = !on;
  view.label.hidden = !on;
  if (!on) return;
  view.bar.classList.toggle('flipped', !personWhite);
  view.fill.style.height = `${whiteFill(whiteShare)}%`;
  view.label.textContent = barLabel(whiteShare, text);
  view.bar.setAttribute('aria-label', title);
  view.bar.title = title;
}
