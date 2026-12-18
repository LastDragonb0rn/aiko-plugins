/** The little players standing at a table: the chess board's, for people and companions. */
import { Player } from '../chess/page/player';
import type { Seat } from './seats';

const PERSON = { skin: '#e9c7ad', hair: '#2b2622', top: '#5b6b86', bottom: '#2c2c33', tails: false };
const FRIEND = { skin: '#efd2bb', hair: '#6b4a2f', top: '#7a5c8a', bottom: '#2c2c33', tails: false };

/** A figure for this seat: her own look for the companion here, an orb for one with no body. */
export function figureFor(seat: Seat, character?: { body: boolean; orb: string }): Player {
  if (seat.kind === 'companion') {
    const own = seat.id === 'her' ? character : undefined;
    if (own && !own.body) return new Player({ orb: own.orb || '#4aa3ff' });
    if (!seat.body) return new Player({ orb: '#4aa3ff' });
    return new Player('aiko');
  }
  return new Player(seat.id === 'owner' ? PERSON : FRIEND);
}
