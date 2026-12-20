/** Battleship's own words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`); the lobby's are shared. */
import { makeText, type Words } from '../../_table/words.ts';
import { VIEW_WORDS } from '../../_table/view.ts';

const WORDS: Words = {
  ...VIEW_WORDS,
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
  // The flat view (roadmap 6.5.7): aim first, then «Fire».
  'Your shot: tap a cell on their sea, then Fire': {
    uk: 'Ваш постріл: торкніться клітинки на їхньому морі, потім «Вогонь»',
    ru: 'Ваш выстрел: коснитесь клетки на их море, потом «Огонь»',
    es: 'Su disparo: toque una casilla en el mar contrario y luego «Fuego»',
    ja: 'あなたの攻撃です：相手の海のマスをタップしてから「発射」を押してください',
  },
  Fire: { uk: 'Вогонь', ru: 'Огонь', es: 'Fuego', ja: '発射' },
  'Fire at {cell}': { uk: 'Вогонь по {cell}', ru: 'Огонь по {cell}', es: 'Fuego a {cell}', ja: '{cell}に発射' },
  'Aim left': { uk: 'Приціл ліворуч', ru: 'Прицел влево', es: 'Apuntar a la izquierda', ja: '照準を左へ' },
  'Aim right': { uk: 'Приціл праворуч', ru: 'Прицел вправо', es: 'Apuntar a la derecha', ja: '照準を右へ' },
  'Aim up': { uk: 'Приціл вгору', ru: 'Прицел вверх', es: 'Apuntar arriba', ja: '照準を上へ' },
  'Aim down': { uk: 'Приціл вниз', ru: 'Прицел вниз', es: 'Apuntar abajo', ja: '照準を下へ' },
  'Their sea': { uk: 'Їхнє море', ru: 'Их море', es: 'Mar contrario', ja: '相手の海' },
  'Your sea': { uk: 'Ваше море', ru: 'Ваше море', es: 'Su mar', ja: 'あなたの海' },
  // The «who is winning» bar: the same numbers she is told (decks not hit).
  'Decks left: yours {mine}, theirs {theirs}': {
    uk: 'Палуб лишилось: ваших {mine}, їхніх {theirs}',
    ru: 'Палуб осталось: ваших {mine}, их {theirs}',
    es: 'Casillas de barco a flote: suyas {mine}, contrarias {theirs}',
    ja: '残りの甲板：あなた側 {mine}、相手側 {theirs}',
  },
};

const made = makeText(WORDS);
export const text = made.text;
export const KEYS = made.keys;
