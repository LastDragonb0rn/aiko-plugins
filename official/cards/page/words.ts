/** The card table's own words in English, Ukrainian and Russian (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';

const WORDS: Words = {
  Poker: { uk: 'Покер', ru: 'Покер' },
  Durak: { uk: 'Дурень', ru: 'Дурак' },
  'Next hand': { uk: 'Наступна роздача', ru: 'Следующая раздача' },
  Fold: { uk: 'Скинути', ru: 'Сбросить' },
  Check: { uk: 'Чек', ru: 'Чек' },
  'Call {n}': { uk: 'Колл {n}', ru: 'Колл {n}' },
  'Raise to {n}': { uk: 'Рейз до {n}', ru: 'Рейз до {n}' },
  'All in {n}': { uk: 'Ва-банк {n}', ru: 'Ва-банк {n}' },
  Take: { uk: 'Беру', ru: 'Беру' },
  Beaten: { uk: 'Бито', ru: 'Бито' },
  Done: { uk: 'Все', ru: 'Всё' },
  'Pot {n}': { uk: 'Банк {n}', ru: 'Банк {n}' },
  'Trump': { uk: 'Козир', ru: 'Козырь' },
  '{name} won {n}': { uk: '{name} виграє {n}', ru: '{name} выигрывает {n}' },
  '{name} is the durak': { uk: '{name} — дурень', ru: '{name} — дурак' },
  '{name} won the game': { uk: '{name} виграє гру', ru: '{name} выигрывает игру' },
  'Tap a card to attack': { uk: 'Торкніться карти, щоб піти', ru: 'Коснитесь карты, чтобы пойти' },
  'Tap a card to beat': { uk: 'Торкніться карти, щоб побити', ru: 'Коснитесь карты, чтобы побить' },
  'Play chips only': { uk: 'Лише ігрові фішки', ru: 'Только игровые фишки' },
  'You won {n}': { uk: 'Ви виграєте {n}', ru: 'Вы выигрываете {n}' },
  'You are the durak': { uk: 'Ви — дурень', ru: 'Вы — дурак' },
  'You won the game': { uk: 'Ви виграєте гру', ru: 'Вы выигрываете игру' },
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
