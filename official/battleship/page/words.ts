/** Battleship's own words in English, Ukrainian and Russian (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';

const WORDS: Words = {
  Battleship: { uk: 'Морський бій', ru: 'Морской бой' },
  'Shuffle the ships': { uk: 'Перемішати кораблі', ru: 'Перемешать корабли' },
  Ready: { uk: 'Готово', ru: 'Готово' },
  'Place your ships: shuffle until you like them, then Ready': {
    uk: 'Розставте кораблі: перемішуйте, доки не сподобається, потім «Готово»',
    ru: 'Расставьте корабли: перемешивайте, пока не понравится, потом «Готово»',
  },
  '{name} is placing the ships…': { uk: '{name} розставляє кораблі…', ru: '{name} расставляет корабли…' },
  'Your shot: tap a cell on their sea': {
    uk: 'Ваш постріл: торкніться клітинки на їхньому морі',
    ru: 'Ваш выстрел: коснитесь клетки на их море',
  },
  '{name} is aiming…': { uk: '{name} цілиться…', ru: '{name} целится…' },
  'Miss': { uk: 'Мимо', ru: 'Мимо' },
  'Hit!': { uk: 'Влучання!', ru: 'Попадание!' },
  'Sunk!': { uk: 'Потоплено!', ru: 'Потоплен!' },
  'Your side won': { uk: 'Ваша сторона перемогла', ru: 'Ваша сторона победила' },
  'Your side lost': { uk: 'Ваша сторона програла', ru: 'Ваша сторона проиграла' },
  'Ships left: {n}': { uk: 'Кораблів лишилось: {n}', ru: 'Кораблей осталось: {n}' },
  'Two sides: two people, or you and your companion': {
    uk: 'Дві сторони: двоє людей або ви з компаньйоном',
    ru: 'Две стороны: два человека или вы с компаньоном',
  },
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
