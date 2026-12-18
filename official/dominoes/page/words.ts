/** Dominoes' own words in English, Ukrainian and Russian (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';

const WORDS: Words = {
  Dominoes: { uk: 'Доміно', ru: 'Домино' },
  'Your move: tap a tile': { uk: 'Ваш хід: торкніться кісточки', ru: 'Ваш ход: коснитесь костяшки' },
  'Your move: start with {tile}': { uk: 'Ваш хід: почніть з {tile}', ru: 'Ваш ход: начните с {tile}' },
  'Nothing fits: take from the boneyard': { uk: 'Нічого не підходить: візьміть з базару', ru: 'Ничего не подходит: возьмите с базара' },
  'Nothing fits: pass': { uk: 'Нічого не підходить: пропустіть хід', ru: 'Ничего не подходит: пропустите ход' },
  'Take a tile': { uk: 'Взяти кісточку', ru: 'Взять костяшку' },
  Pass: { uk: 'Пропустити', ru: 'Пропустить' },
  'On the left': { uk: 'Ліворуч', ru: 'Слева' },
  'On the right': { uk: 'Праворуч', ru: 'Справа' },
  'Which end?': { uk: 'На який кінець?', ru: 'На какой конец?' },
  'Boneyard: {n}': { uk: 'Базар: {n}', ru: 'Базар: {n}' },
  'Tiles: {n}': { uk: 'Кісточок: {n}', ru: 'Костяшек: {n}' },
  'Points: {n}': { uk: 'Очки: {n}', ru: 'Очки: {n}' },
  'You won (+{n})': { uk: 'Ви виграли (+{n})', ru: 'Вы выиграли (+{n})' },
  'Round: {name} (+{n})': { uk: 'Раунд: {name} (+{n})', ru: 'Раунд: {name} (+{n})' },
  'Nobody can move: a shared win': { uk: 'Ходів немає: перемога порівну', ru: 'Ходов нет: победа поровну' },
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
