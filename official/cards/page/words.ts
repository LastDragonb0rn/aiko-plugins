/** The page's few words in English, Ukrainian and Russian (`aiko.lang`). */

const WORDS: Record<string, { uk: string; ru: string }> = {
  Poker: { uk: 'Покер', ru: 'Покер' },
  Durak: { uk: 'Дурень', ru: 'Дурак' },
  'Your name': { uk: "Ваше ім'я", ru: 'Ваше имя' },
  'Sit down': { uk: 'Сісти за стіл', ru: 'Сесть за стол' },
  'Get up': { uk: 'Встати', ru: 'Встать' },
  'With my companion': { uk: 'З моїм компаньйоном', ru: 'С моим компаньоном' },
  Start: { uk: 'Почати', ru: 'Начать' },
  'Next hand': { uk: 'Наступна роздача', ru: 'Следующая раздача' },
  'New game': { uk: 'Нова гра', ru: 'Новая игра' },
  'Waiting for players': { uk: 'Чекаємо гравців', ru: 'Ждём игроков' },
  'Your move': { uk: 'Ваш хід', ru: 'Ваш ход' },
  '{name} is thinking…': { uk: '{name} думає…', ru: '{name} думает…' },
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
  'Two players at least': { uk: 'Потрібно щонайменше двоє', ru: 'Нужно минимум двое' },
  'Sound: on': { uk: 'Звук: увімк.', ru: 'Звук: вкл.' },
  'Sound: off': { uk: 'Звук: вимк.', ru: 'Звук: выкл.' },
  you: { uk: 'ви', ru: 'вы' },
  'You won {n}': { uk: 'Ви виграєте {n}', ru: 'Вы выигрываете {n}' },
  'You are the durak': { uk: 'Ви — дурень', ru: 'Вы — дурак' },
  'You won the game': { uk: 'Ви виграєте гру', ru: 'Вы выигрываете игру' },
};

export function text(key: string, values: Record<string, string | number> = {}): string {
  const lang = window.aiko?.lang === 'uk' || window.aiko?.lang === 'ru' ? window.aiko.lang : 'en';
  const raw = lang === 'en' ? key : (WORDS[key]?.[lang] ?? key);
  return raw.replace(/\{(\w+)\}/g, (_, name: string) => String(values[name] ?? ''));
}

export const KEYS = Object.keys(WORDS);
