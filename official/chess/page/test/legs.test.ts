// Bug (NZ, 2026-12-18): on short castling the king walked over and then
// stood next to the rook, which had not moved; the rook only jumped to its
// square once the next move had been shown. The page carried the king alone
// and left the rook to the board being set after the queue emptied.
// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { legsOf } from '../legs.ts';

const sq = (name: string) => name.charCodeAt(0) - 97 + (Number(name[1]) - 1) * 8;

function board(placed: Record<string, string>): string[] {
  const squares = Array<string>(64).fill('');
  for (const [name, code] of Object.entries(placed)) squares[sq(name)] = code;
  return squares;
}

test('short castling carries the rook too, right after the king', () => {
  const legs = legsOf('e1g1', board({ e1: 'K', h1: 'R' }));
  assert.deepEqual(legs, [
    { from: sq('e1'), to: sq('g1'), taken: null },
    { from: sq('h1'), to: sq('f1'), taken: null },
  ]);
});

test('long castling, and black castling, carry their rook', () => {
  assert.deepEqual(legsOf('e1c1', board({ e1: 'K', a1: 'R' }))[1], { from: sq('a1'), to: sq('d1'), taken: null });
  assert.deepEqual(legsOf('e8g8', board({ e8: 'k', h8: 'r' }))[1], { from: sq('h8'), to: sq('f8'), taken: null });
  assert.deepEqual(legsOf('e8c8', board({ e8: 'k', a8: 'r' }))[1], { from: sq('a8'), to: sq('d8'), taken: null });
});

test('an ordinary king step is one leg', () => {
  assert.equal(legsOf('e1f1', board({ e1: 'K', h1: 'R' })).length, 1);
});

test('a capture names the piece taken; en passant takes the pawn beside', () => {
  assert.deepEqual(legsOf('e4d5', board({ e4: 'P', d5: 'p' })), [{ from: sq('e4'), to: sq('d5'), taken: sq('d5') }]);
  assert.deepEqual(legsOf('e5d6', board({ e5: 'P', d5: 'p' })), [{ from: sq('e5'), to: sq('d6'), taken: sq('d5') }]);
  assert.deepEqual(legsOf('d4e3', board({ d4: 'p', e4: 'P' })), [{ from: sq('d4'), to: sq('e3'), taken: sq('e4') }]);
});
