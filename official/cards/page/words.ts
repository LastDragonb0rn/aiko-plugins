/** The card table's own words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';
import { VIEW_WORDS } from '../../_table/view.ts';

const WORDS: Words = {
  Poker: { uk: 'Покер', ru: 'Покер', es: 'Póquer', ja: 'ポーカー' },
  Durak: { uk: 'Дурень', ru: 'Дурак', es: 'Durak', ja: 'ドゥラク' },
  'Next hand': { uk: 'Наступна роздача', ru: 'Следующая раздача', es: 'Siguiente mano', ja: '次のハンド' },
  Fold: { uk: 'Скинути', ru: 'Сбросить', es: 'Retirarse', ja: 'フォールド' },
  Check: { uk: 'Чек', ru: 'Чек', es: 'Pasar', ja: 'チェック' },
  'Call {n}': { uk: 'Колл {n}', ru: 'Колл {n}', es: 'Igualar {n}', ja: 'コール {n}' },
  'Raise to {n}': { uk: 'Рейз до {n}', ru: 'Рейз до {n}', es: 'Subir a {n}', ja: '{n}にレイズ' },
  'All in {n}': { uk: 'Ва-банк {n}', ru: 'Ва-банк {n}', es: 'Apostar todo {n}', ja: 'オールイン {n}' },
  Take: { uk: 'Беру', ru: 'Беру', es: 'Recoger', ja: '引き取る' },
  Beaten: { uk: 'Бито', ru: 'Бито', es: 'Cubiertas', ja: '防ぎ切った' },
  // While the cards of an ended bout are still in sight (CD18).
  'Beaten: the cards leave the table': { uk: 'Бито: карти йдуть зі столу', ru: 'Бито: карты уходят со стола', es: 'Cubiertas: las cartas salen de la mesa', ja: '防ぎ切り：カードは場から流れます' },
  'You take the cards': { uk: 'Ви берете карти', ru: 'Вы берёте карты', es: 'Usted recoge las cartas', ja: 'カードを引き取ります' },
  '{name} takes the cards': { uk: '{name} бере карти', ru: '{name} берёт карты', es: '{name} recoge las cartas', ja: '{name}がカードを引き取ります' },
  Done: { uk: 'Все', ru: 'Всё', es: 'Hecho', ja: '完了' },
  'Pot {n}': { uk: 'Банк {n}', ru: 'Банк {n}', es: 'Bote {n}', ja: 'ポット {n}' },
  'Trump': { uk: 'Козир', ru: 'Козырь', es: 'Triunfo', ja: '切り札' },
  '{name} won {n}': { uk: '{name} виграє {n}', ru: '{name} выигрывает {n}', es: '{name} ganó {n}', ja: '{name}が{n}を獲得' },
  '{name} is the durak': { uk: '{name} — дурень', ru: '{name} — дурак', es: '{name} es el durak', ja: '{name}がドゥラク（負け）です' },
  '{name} won the game': { uk: '{name} виграє гру', ru: '{name} выигрывает игру', es: '{name} ganó la partida', ja: '{name}がゲームに勝ちました' },
  'Tap a card to attack': { uk: 'Торкніться карти, щоб піти', ru: 'Коснитесь карты, чтобы пойти', es: 'Toque una carta para atacar', ja: 'カードをタップして攻撃' },
  'Tap a card to beat': { uk: 'Торкніться карти, щоб побити', ru: 'Коснитесь карты, чтобы побить', es: 'Toque una carta para cubrir', ja: 'カードをタップして防御' },
  'Play chips only': { uk: 'Лише ігрові фішки', ru: 'Только игровые фишки', es: 'Solo fichas de juego', ja: 'ゲーム用チップのみ' },
  'You won {n}': { uk: 'Ви виграєте {n}', ru: 'Вы выигрываете {n}', es: 'Ha ganado {n}', ja: '{n}を獲得しました' },
  'You are the durak': { uk: 'Ви — дурень', ru: 'Вы — дурак', es: 'Usted es el durak', ja: 'あなたがドゥラク（負け）です' },
  'You won the game': { uk: 'Ви виграєте гру', ru: 'Вы выигрываете игру', es: 'Ha ganado la partida', ja: 'ゲームに勝ちました' },
  // The flat view and the «who is winning» bar (roadmap 6.5.7).
  'Chips: yours {mine}, the most of the others {theirs}': {
    uk: 'Фішки: ваші {mine}, найбільше в інших {theirs}',
    ru: 'Фишки: ваши {mine}, больше всех у других {theirs}',
    es: 'Fichas: suyas {mine}, el que más tiene de los demás {theirs}',
    ja: 'チップ：あなた {mine}、他の人の最多 {theirs}',
  },
  'Cards in hand: yours {mine}, the fewest of the others {theirs} (fewer is better)': {
    uk: 'Карт у руці: ваших {mine}, найменше в інших {theirs} (менше — краще)',
    ru: 'Карт на руках: ваших {mine}, меньше всех у других {theirs} (меньше — лучше)',
    es: 'Cartas en mano: suyas {mine}, el que menos tiene de los demás {theirs} (menos es mejor)',
    ja: '手札：あなた {mine}、他の人の最少 {theirs}（少ないほど有利）',
  },
  'Deck: {n}': { uk: 'Колода: {n}', ru: 'Колода: {n}', es: 'Mazo: {n}', ja: '山札：{n}' },
  ...VIEW_WORDS,
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
