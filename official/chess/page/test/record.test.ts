// Chess 2.0 (owner, 2026-12-22: «the move history on top is ugly»): the move
// list, what each side has taken and who is ahead, around the board.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { listMoves, materialLead, takenBy } from '../record.ts';

test('the move list numbers white\'s moves and shows the piece apart from the square', () => {
  const list = listMoves([{ san: 'e4', by: 'you' }, { san: 'Nf6', by: 'her' }, { san: 'O-O', by: 'you' }, { san: 'Qxd2+', by: 'her' }]);
  assert.deepEqual(list.map((m) => m.number), [1, null, 2, null]);
  assert.deepEqual(list.map((m) => [m.piece, m.rest]), [['', 'e4'], ['n', 'f6'], ['', 'O-O'], ['q', 'xd2+']]);
});

test('taken pieces keep the colour of the side that lost them, the strongest first', () => {
  const moves = [
    { san: 'exd5', by: 'you' as const, took: 'P' },
    { san: 'Qxd5', by: 'her' as const, took: 'P' },
    { san: 'Nxd5', by: 'you' as const, took: 'Q' },
  ];
  assert.deepEqual(takenBy(moves, 'you', true), ['q', 'p']);
  assert.deepEqual(takenBy(moves, 'her', false), ['P']);
});

test('the lead counts the pieces on the board, so a new queen counts too', () => {
  assert.equal(materialLead(['K', 'k', '', 'Q', 'p']), 8);
  assert.equal(materialLead(['K', 'k', 'r', 'P']), -4);
});
