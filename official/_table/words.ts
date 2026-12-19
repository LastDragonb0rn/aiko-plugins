/** Words every table page shows, in English, Ukrainian and Russian (`aiko.lang`). */

export type Words = Record<string, { uk: string; ru: string }>;

export const LOBBY: Words = {
  'Your name': { uk: "Ваше ім'я", ru: 'Ваше имя' },
  'Sit down': { uk: 'Сісти', ru: 'Сесть' },
  'Get up': { uk: 'Встати', ru: 'Встать' },
  'With my companion': { uk: 'З моїм компаньйоном', ru: 'С моим компаньоном' },
  Start: { uk: 'Почати', ru: 'Начать' },
  'New game': { uk: 'Нова гра', ru: 'Новая игра' },
  'Waiting for players': { uk: 'Чекаємо гравців', ru: 'Ждём игроков' },
  'Your move': { uk: 'Ваш хід', ru: 'Ваш ход' },
  '{name} is thinking…': { uk: '{name} думає…', ru: '{name} думает…' },
  'Two players at least': { uk: 'Потрібно щонайменше двоє', ru: 'Нужно минимум двое' },
  'Sound: on': { uk: 'Звук: увімк.', ru: 'Звук: вкл.' },
  'Sound: off': { uk: 'Звук: вимк.', ru: 'Звук: выкл.' },
  you: { uk: 'ви', ru: 'вы' },
  Host: { uk: 'Господар', ru: 'Хозяин' },
  Guest: { uk: 'Гість', ru: 'Гость' },
  'The engine made this move': { uk: 'Цей хід зробив рушій', ru: 'Этот ход сделал движок' },
  // The built-in characters' names, spelled as the app spells them (aisuka M224, N4).
  Aiko: { uk: 'Айко', ru: 'Айко' },
  Jarvis: { uk: 'Джарвіс', ru: 'Джарвис' },
  Vera: { uk: 'Віра', ru: 'Вера' },
  Roxy: { uk: 'Роксі', ru: 'Рокси' },
};

/** Names a seat label spells in the page's letters; any other name stays as written. */
export const CHARACTER_NAMES = ['Aiko', 'Jarvis', 'Vera', 'Roxy'];

/** A page's `text(key, values)`: its own words over the lobby's. */
export function makeText(own: Words): { text: (key: string, values?: Record<string, string | number>) => string; keys: string[] } {
  const all: Words = { ...LOBBY, ...own };
  const text = (key: string, values: Record<string, string | number> = {}): string => {
    const lang = (globalThis as any).window?.aiko?.lang;
    const raw = lang === 'uk' || lang === 'ru' ? (all[key]?.[lang as 'uk' | 'ru'] ?? key) : key;
    return raw.replace(/\{(\w+)\}/g, (_, name: string) => String(values[name] ?? ''));
  };
  return { text, keys: Object.keys(all) };
}
