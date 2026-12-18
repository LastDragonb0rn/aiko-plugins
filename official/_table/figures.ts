/** The little players standing at a table: the chess board's, for people and companions. */
import { AIKO, PERSON, Player, type Look } from '../chess/page/player';
import type { Aiko } from './client.ts';
import type { Seat } from './seats.ts';

/** A friend: the person's figure with brown hair and a purple hoodie. */
const FRIEND: Look = { ...PERSON, skin: '#efd2bb', hair: '#6b4a2f', hairEnd: '#6b4a2f', top: '#7a5c8a', accent: '#5e4470' };

/**
 * A figure for this seat. The companion on this device wears her own VRM
 * when the app hands it over (`aiko.avatar()`, D147); until then, with no
 * VRM or in an older app, and for a friend's companion, she is the built
 * figure; a character with no body is an orb.
 */
export function figureFor(seat: Seat, aiko: Pick<Aiko, 'character' | 'avatar'>): Player {
  if (seat.kind === 'companion') {
    const own = seat.id === 'her' ? aiko.character : undefined;
    if (own && !own.body) return new Player({ orb: own.orb || '#4aa3ff' });
    if (!seat.body) return new Player({ orb: '#4aa3ff' });
    const figure = new Player(AIKO);
    if (own && typeof aiko.avatar === 'function') {
      aiko
        .avatar()
        .then((model) => (model ? figure.wear(model) : undefined))
        .catch((error: unknown) => console.warn('Her VRM did not load; the built figure plays', error));
    }
    return figure;
  }
  return new Player(seat.id === 'owner' ? PERSON : FRIEND);
}

/** Put a seat's name over a figure at screen point (x, y), kept on screen and under the status line. */
export function placeLabel(label: HTMLElement, x: number, y: number): void {
  const status = document.querySelector('.hud')?.getBoundingClientRect();
  const top = Math.max(64, (status?.bottom ?? 54) + label.offsetHeight + 8);
  const half = label.offsetWidth / 2 + 8;
  label.style.left = `${Math.min(window.innerWidth - half, Math.max(half, x))}px`;
  label.style.top = `${Math.max(top, y)}px`;
}
