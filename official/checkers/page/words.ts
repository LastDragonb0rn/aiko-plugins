/** The page's few words in English, Ukrainian and Russian (`aiko.lang`). */

const WORDS: Record<string, { uk: string; ru: string }> = {
  'Your move': { uk: 'Ваш хід', ru: 'Ваш ход' },
  'Your move: you must take': { uk: 'Ваш хід: треба бити', ru: 'Ваш ход: нужно бить' },
  'Animations: on': { uk: 'Анімації: увімк.', ru: 'Анимации: вкл.' },
  'Animations: off': { uk: 'Анімації: вимк.', ru: 'Анимации: выкл.' },
  'Sound: on': { uk: 'Звук: увімк.', ru: 'Звук: вкл.' },
  'Sound: off': { uk: 'Звук: вимк.', ru: 'Звук: выкл.' },
  'Thinking…': { uk: 'Думає…', ru: 'Думает…' },
  'The engine made this move': { uk: 'Цей хід зробив рушій', ru: 'Этот ход сделал движок' },
  'she won': { uk: 'Ви програли', ru: 'Вы проиграли' },
  'the person won': { uk: 'Ви виграли!', ru: 'Вы выиграли!' },
  draw: { uk: 'Нічия', ru: 'Ничья' },
  'she won (the person resigned)': { uk: 'Ви здалися', ru: 'Вы сдались' },
  'New game: I play white': { uk: 'Нова гра: я білими', ru: 'Новая игра: я белыми' },
  'New game: I play black': { uk: 'Нова гра: я чорними', ru: 'Новая игра: я чёрными' },
};

const ENGLISH: Record<string, string> = {
  'she won': 'You lost',
  'the person won': 'You won!',
  draw: 'Draw',
  'she won (the person resigned)': 'You resigned',
};

export const KEYS = [...Object.keys(WORDS)];

export function text(key: string, lang = (globalThis as { aiko?: { lang?: string } }).aiko?.lang): string {
  const l = lang === 'uk' || lang === 'ru' ? lang : 'en';
  return l === 'en' ? (ENGLISH[key] ?? key) : (WORDS[key]?.[l] ?? ENGLISH[key] ?? key);
}
