// The panels around the board (roadmap 6.3.24): a numbered move list and the pieces each side took.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { listMoves, takenBy } from '../record.ts';

test('the move list numbers white moves only', () => {
  const listed = listMoves([
    { san: 'c3-d4', by: 'you' },
    { san: 'f6-e5', by: 'her' },
    { san: 'd4:f6', by: 'you', took: ['e5'] },
  ]);
  assert.deepEqual(listed, [
    { number: 1, san: 'c3-d4' },
    { number: null, san: 'f6-e5' },
    { number: 2, san: 'd4:f6' },
  ]);
});

test('each side counts the pieces it took, a multi-jump counting every one', () => {
  const moves = [
    { san: 'c3:e5:g7', by: 'you' as const, took: ['d4', 'f6'] },
    { san: 'h8:f6', by: 'her' as const, took: ['g7'] },
    { san: 'a3-b4', by: 'you' as const },
  ];
  assert.equal(takenBy(moves, 'you'), 2);
  assert.equal(takenBy(moves, 'her'), 1);
});
