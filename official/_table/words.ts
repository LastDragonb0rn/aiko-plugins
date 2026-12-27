/** Words every table page shows, in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`). */

export type Lang = 'uk' | 'ru' | 'es' | 'ja';
export type Words = Record<string, Record<Lang, string>>;

export const LOBBY: Words = {
  'Your name': { uk: "Ваше ім'я", ru: 'Ваше имя', es: 'Su nombre', ja: 'お名前' },
  'Sit down': { uk: 'Сісти', ru: 'Сесть', es: 'Sentarse', ja: '席に着く' },
  'Get up': { uk: 'Встати', ru: 'Встать', es: 'Levantarse', ja: '席を立つ' },
  'With my companion': { uk: 'З моїм компаньйоном', ru: 'С моим компаньоном', es: 'Con mi compañía', ja: 'パートナーと一緒に' },
  Start: { uk: 'Почати', ru: 'Начать', es: 'Empezar', ja: '開始' },
  'New game': { uk: 'Нова гра', ru: 'Новая игра', es: 'Nueva partida', ja: '新しいゲーム' },
  'End this game': { uk: 'Закінчити гру', ru: 'Закончить игру', es: 'Terminar la partida', ja: 'ゲームを終える' },
  'End the game?': { uk: 'Закінчити гру?', ru: 'Закончить игру?', es: '¿Terminar la partida?', ja: 'ゲームを終えますか？' },
  'Waiting for players': { uk: 'Чекаємо гравців', ru: 'Ждём игроков', es: 'Esperando jugadores', ja: 'プレイヤーを待っています' },
  'Your move': { uk: 'Ваш хід', ru: 'Ваш ход', es: 'Su turno', ja: 'あなたの番です' },
  '{name} is thinking…': { uk: '{name} думає…', ru: '{name} думает…', es: '{name} está pensando…', ja: '{name}が考えています…' },
  'Two players at least': { uk: 'Потрібно щонайменше двоє', ru: 'Нужно минимум двое', es: 'Se necesitan al menos dos', ja: '2人以上必要です' },
  'Sound: on': { uk: 'Звук: увімк.', ru: 'Звук: вкл.', es: 'Sonido: sí', ja: 'サウンド：オン' },
  'Sound: off': { uk: 'Звук: вимк.', ru: 'Звук: выкл.', es: 'Sonido: no', ja: 'サウンド：オフ' },
  you: { uk: 'ви', ru: 'вы', es: 'usted', ja: 'あなた' },
  Host: { uk: 'Господар', ru: 'Хозяин', es: 'Anfitrión', ja: 'ホスト' },
  Guest: { uk: 'Гість', ru: 'Гость', es: 'Invitado', ja: 'ゲスト' },
  'You {mine} : {theirs} {name}': { uk: 'Ви {mine} : {theirs} {name}', ru: 'Вы {mine} : {theirs} {name}', es: 'Usted {mine} : {theirs} {name}', ja: 'あなた {mine} : {theirs} {name}' },
  'Score {mine} : {theirs}': { uk: 'Рахунок {mine} : {theirs}', ru: 'Счёт {mine} : {theirs}', es: 'Marcador {mine} : {theirs}', ja: 'スコア {mine} : {theirs}' },
  'draws: {n}': { uk: 'нічиїх: {n}', ru: 'ничьих: {n}', es: 'empates: {n}', ja: '引き分け：{n}' },
  'The engine made this move': { uk: 'Цей хід зробив рушій', ru: 'Этот ход сделал движок', es: 'Esta jugada la hizo el motor', ja: 'この手はエンジンが指しました' },
  // The built-in characters' names, spelled as the app spells them (aisuka M224, N4).
  Aiko: { uk: 'Айко', ru: 'Айко', es: 'Aiko', ja: 'アイコ' },
  Jarvis: { uk: 'Джарвіс', ru: 'Джарвис', es: 'Jarvis', ja: 'ジャーヴィス' },
  Vera: { uk: 'Віра', ru: 'Вера', es: 'Vera', ja: 'ヴェラ' },
  Roxy: { uk: 'Роксі', ru: 'Рокси', es: 'Roxy', ja: 'ロキシー' },
};

/** Names a seat label spells in the page's letters; any other name stays as written. */
export const CHARACTER_NAMES = ['Aiko', 'Jarvis', 'Vera', 'Roxy'];

/** A page's `text(key, values)`: its own words over the lobby's. */
export function makeText(own: Words): { text: (key: string, values?: Record<string, string | number>) => string; keys: string[] } {
  const all: Words = { ...LOBBY, ...own };
  const text = (key: string, values: Record<string, string | number> = {}): string => {
    const lang = (globalThis as any).window?.aiko?.lang;
    const raw = lang === 'uk' || lang === 'ru' || lang === 'es' || lang === 'ja' ? (all[key]?.[lang as Lang] ?? key) : key;
    return raw.replace(/\{(\w+)\}/g, (_, name: string) => String(values[name] ?? ''));
  };
  return { text, keys: Object.keys(all) };
}
