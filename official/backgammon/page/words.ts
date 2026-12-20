/** The nardy board's own words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';
import { VIEW_WORDS } from '../../_table/view.ts';

const WORDS: Words = {
  Nardy: { uk: 'Нарди', ru: 'Нарды', es: 'Backgammon', ja: 'バックギャモン' },
  'Your move: tap a checker, then where it goes': {
    uk: 'Ваш хід: торкніться шашки, потім куди її поставити',
    ru: 'Ваш ход: коснитесь шашки, потом куда её поставить',
    es: 'Su turno: toque una ficha y luego dónde va',
    ja: 'あなたの番です：駒をタップしてから置く場所をタップしてください',
  },
  'No move is possible': { uk: 'Ходити нікуди', ru: 'Ходить некуда', es: 'No hay jugada posible', ja: '動かせる駒がありません' },
  Pass: { uk: 'Пропустити', ru: 'Пропустить', es: 'Pasar', ja: 'パス' },
  'Your side won': { uk: 'Ваша сторона перемогла', ru: 'Ваша сторона победила', es: 'Su lado ganó', ja: 'あなたの側の勝ちです' },
  'Your side lost': { uk: 'Ваша сторона програла', ru: 'Ваша сторона проиграла', es: 'Su lado perdió', ja: 'あなたの側の負けです' },
  'Mars!': { uk: 'Марс!', ru: 'Марс!', es: '¡Mars!', ja: 'マーズ！' },
  'Pips: {n}': { uk: 'Очок до кінця: {n}', ru: 'Очков до конца: {n}', es: 'Puntos: {n}', ja: 'ピップ：{n}' },
  'Off: {n}': { uk: 'Викинуто: {n}', ru: 'Выброшено: {n}', es: 'Fuera: {n}', ja: '上がり：{n}' },
  // The flat board and the «who is winning» bar (roadmap 6.5.7).
  'Bear off': { uk: 'Викинути', ru: 'Выбросить', es: 'Sacar', ja: '上がる' },
  'Pips to go: yours {mine}, theirs {theirs} (fewer is better)': {
    uk: 'Очок до кінця: ваших {mine}, їхніх {theirs} (менше — краще)',
    ru: 'Очков до конца: ваших {mine}, их {theirs} (меньше — лучше)',
    es: 'Puntos por recorrer: suyos {mine}, de ellos {theirs} (menos es mejor)',
    ja: '残りピップ：あなた {mine}、相手 {theirs}（少ないほど有利）',
  },
  'Point {n}': { uk: 'Пункт {n}', ru: 'Пункт {n}', es: 'Punta {n}', ja: 'ポイント {n}' },
  ...VIEW_WORDS,
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
