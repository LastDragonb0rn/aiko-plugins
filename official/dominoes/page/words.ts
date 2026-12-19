/** Dominoes' own words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';

const WORDS: Words = {
  Dominoes: { uk: 'Доміно', ru: 'Домино', es: 'Dominó', ja: 'ドミノ' },
  'Your move: tap a tile': { uk: 'Ваш хід: торкніться кісточки', ru: 'Ваш ход: коснитесь костяшки', es: 'Su turno: toque una ficha', ja: 'あなたの番です：牌をタップしてください' },
  'Your move: start with {tile}': { uk: 'Ваш хід: почніть з {tile}', ru: 'Ваш ход: начните с {tile}', es: 'Su turno: empiece con {tile}', ja: 'あなたの番です：{tile}から始めてください' },
  'Nothing fits: take from the boneyard': { uk: 'Нічого не підходить: візьміть з базару', ru: 'Ничего не подходит: возьмите с базара', es: 'Nada encaja: robe del pozo', ja: '出せる牌がありません：山から引いてください' },
  'Nothing fits: pass': { uk: 'Нічого не підходить: пропустіть хід', ru: 'Ничего не подходит: пропустите ход', es: 'Nada encaja: pase', ja: '出せる牌がありません：パスしてください' },
  'Take a tile': { uk: 'Взяти кісточку', ru: 'Взять костяшку', es: 'Robar una ficha', ja: '牌を引く' },
  Pass: { uk: 'Пропустити', ru: 'Пропустить', es: 'Pasar', ja: 'パス' },
  'On the left': { uk: 'Ліворуч', ru: 'Слева', es: 'A la izquierda', ja: '左に' },
  'On the right': { uk: 'Праворуч', ru: 'Справа', es: 'A la derecha', ja: '右に' },
  'Which end?': { uk: 'На який кінець?', ru: 'На какой конец?', es: '¿En qué extremo?', ja: 'どちらの端に？' },
  'Boneyard: {n}': { uk: 'Базар: {n}', ru: 'Базар: {n}', es: 'Pozo: {n}', ja: '山：{n}' },
  'Tiles: {n}': { uk: 'Кісточок: {n}', ru: 'Костяшек: {n}', es: 'Fichas: {n}', ja: '牌：{n}' },
  'Points: {n}': { uk: 'Очки: {n}', ru: 'Очки: {n}', es: 'Puntos: {n}', ja: '点数：{n}' },
  'You won (+{n})': { uk: 'Ви виграли (+{n})', ru: 'Вы выиграли (+{n})', es: 'Ha ganado (+{n})', ja: 'あなたの勝ちです（+{n}）' },
  'Round: {name} (+{n})': { uk: 'Раунд: {name} (+{n})', ru: 'Раунд: {name} (+{n})', es: 'Ronda: {name} (+{n})', ja: 'ラウンド：{name}（+{n}）' },
  'Nobody can move: a shared win': { uk: 'Ходів немає: перемога порівну', ru: 'Ходов нет: победа поровну', es: 'Nadie puede mover: victoria compartida', ja: '誰も動けません：引き分け勝ち' },
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
