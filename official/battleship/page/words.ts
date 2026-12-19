/** Battleship's own words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';

const WORDS: Words = {
  Battleship: { uk: 'Морський бій', ru: 'Морской бой', es: 'Batalla naval', ja: 'バトルシップ' },
  'Shuffle the ships': { uk: 'Перемішати кораблі', ru: 'Перемешать корабли', es: 'Recolocar los barcos', ja: '船を並べ直す' },
  Ready: { uk: 'Готово', ru: 'Готово', es: 'Listo', ja: '準備完了' },
  'Place your ships: shuffle until you like them, then Ready': {
    uk: 'Розставте кораблі: перемішуйте, доки не сподобається, потім «Готово»',
    ru: 'Расставьте корабли: перемешивайте, пока не понравится, потом «Готово»',
    es: 'Coloque sus barcos: recolóquelos hasta que le gusten y luego «Listo»',
    ja: '船を配置してください：気に入るまで並べ直し、「準備完了」を押してください',
  },
  '{name} is placing the ships…': { uk: '{name} розставляє кораблі…', ru: '{name} расставляет корабли…', es: '{name} está colocando los barcos…', ja: '{name}が船を配置しています…' },
  'Your shot: tap a cell on their sea': {
    uk: 'Ваш постріл: торкніться клітинки на їхньому морі',
    ru: 'Ваш выстрел: коснитесь клетки на их море',
    es: 'Su disparo: toque una casilla en el mar contrario',
    ja: 'あなたの攻撃です：相手の海のマスをタップしてください',
  },
  '{name} is aiming…': { uk: '{name} цілиться…', ru: '{name} целится…', es: '{name} está apuntando…', ja: '{name}が狙っています…' },
  'Miss': { uk: 'Мимо', ru: 'Мимо', es: 'Agua', ja: '外れ' },
  'Hit!': { uk: 'Влучання!', ru: 'Попадание!', es: '¡Tocado!', ja: '命中！' },
  'Sunk!': { uk: 'Потоплено!', ru: 'Потоплен!', es: '¡Hundido!', ja: '撃沈！' },
  'Your side won': { uk: 'Ваша сторона перемогла', ru: 'Ваша сторона победила', es: 'Su lado ganó', ja: 'あなたの側の勝ちです' },
  'Your side lost': { uk: 'Ваша сторона програла', ru: 'Ваша сторона проиграла', es: 'Su lado perdió', ja: 'あなたの側の負けです' },
  'Ships left: {n}': { uk: 'Кораблів лишилось: {n}', ru: 'Кораблей осталось: {n}', es: 'Barcos restantes: {n}', ja: '残りの船：{n}' },
  'Two sides: two people, or you and your companion': {
    uk: 'Дві сторони: двоє людей або ви з компаньйоном',
    ru: 'Две стороны: два человека или вы с компаньоном',
    es: 'Dos lados: dos personas, o usted y su compañía',
    ja: '2つの陣営：2人、またはあなたとパートナー',
  },
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
