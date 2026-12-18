/** The nardy board's own words in English, Ukrainian and Russian (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';

const WORDS: Words = {
  Nardy: { uk: 'Нарди', ru: 'Нарды' },
  'Your move: tap a checker, then where it goes': {
    uk: 'Ваш хід: торкніться шашки, потім куди її поставити',
    ru: 'Ваш ход: коснитесь шашки, потом куда её поставить',
  },
  'No move is possible': { uk: 'Ходити нікуди', ru: 'Ходить некуда' },
  Pass: { uk: 'Пропустити', ru: 'Пропустить' },
  'Your side won': { uk: 'Ваша сторона перемогла', ru: 'Ваша сторона победила' },
  'Your side lost': { uk: 'Ваша сторона програла', ru: 'Ваша сторона проиграла' },
  'Mars!': { uk: 'Марс!', ru: 'Марс!' },
  'Pips: {n}': { uk: 'Очок до кінця: {n}', ru: 'Очков до конца: {n}' },
  'Off: {n}': { uk: 'Викинуто: {n}', ru: 'Выброшено: {n}' },
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
