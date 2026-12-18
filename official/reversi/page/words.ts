/** Reversi's own words in English, Ukrainian and Russian (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';

const WORDS: Words = {
  Reversi: { uk: 'Реверсі', ru: 'Реверси' },
  'Your move: tap a lit cell': { uk: 'Ваш хід: торкніться підсвіченої клітинки', ru: 'Ваш ход: коснитесь подсвеченной клетки' },
  'No move: the turn passes': { uk: 'Ходу немає: хід переходить', ru: 'Хода нет: ход переходит' },
  'Your side won': { uk: 'Ваша сторона перемогла', ru: 'Ваша сторона победила' },
  'Your side lost': { uk: 'Ваша сторона програла', ru: 'Ваша сторона проиграла' },
  Draw: { uk: 'Нічия', ru: 'Ничья' },
  'Discs: {n}': { uk: 'Фішок: {n}', ru: 'Фишек: {n}' },
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
