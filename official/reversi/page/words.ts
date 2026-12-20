/** Reversi's own words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';
import { VIEW_WORDS } from '../../_table/view.ts';

const WORDS: Words = {
  Reversi: { uk: 'Реверсі', ru: 'Реверси', es: 'Reversi', ja: 'リバーシ' },
  'Your move: tap a lit cell': { uk: 'Ваш хід: торкніться підсвіченої клітинки', ru: 'Ваш ход: коснитесь подсвеченной клетки', es: 'Su turno: toque una casilla iluminada', ja: 'あなたの番です：光っているマスをタップしてください' },
  'No move: the turn passes': { uk: 'Ходу немає: хід переходить', ru: 'Хода нет: ход переходит', es: 'Sin jugada: el turno pasa', ja: '置ける場所がありません：手番をパスします' },
  'Your side won': { uk: 'Ваша сторона перемогла', ru: 'Ваша сторона победила', es: 'Su lado ganó', ja: 'あなたの側の勝ちです' },
  'Your side lost': { uk: 'Ваша сторона програла', ru: 'Ваша сторона проиграла', es: 'Su lado perdió', ja: 'あなたの側の負けです' },
  Draw: { uk: 'Нічия', ru: 'Ничья', es: 'Empate', ja: '引き分け' },
  'Discs: {n}': { uk: 'Фішок: {n}', ru: 'Фишек: {n}', es: 'Fichas: {n}', ja: '石：{n}' },
  // The «who is winning» bar (roadmap 6.5.7).
  'Discs: yours {mine}, theirs {theirs}': { uk: 'Фішки: ваші {mine}, їхні {theirs}', ru: 'Фишки: ваши {mine}, их {theirs}', es: 'Fichas: suyas {mine}, de ellos {theirs}', ja: '石：あなた {mine}、相手 {theirs}' },
  ...VIEW_WORDS,
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
