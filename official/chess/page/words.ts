/** The page's few words in English, Ukrainian and Russian (`aiko.lang`). */

const WORDS: Record<string, { uk: string; ru: string }> = {
  'Your move': { uk: 'Ваш хід', ru: 'Ваш ход' },
  'Check! Your move': { uk: 'Шах! Ваш хід', ru: 'Шах! Ваш ход' },
  'Animations: on': { uk: 'Анімації: увімк.', ru: 'Анимации: вкл.' },
  'Animations: off': { uk: 'Анімації: вимк.', ru: 'Анимации: выкл.' },
  'Sound: on': { uk: 'Звук: увімк.', ru: 'Звук: вкл.' },
  'Sound: off': { uk: 'Звук: вимк.', ru: 'Звук: выкл.' },
  'Who is winning: on': { uk: 'Хто виграє: увімк.', ru: 'Кто выигрывает: вкл.' },
  'Who is winning: off': { uk: 'Хто виграє: вимк.', ru: 'Кто выигрывает: выкл.' },
  'White {white}%, black {black}%': { uk: 'Білі {white}%, чорні {black}%', ru: 'Белые {white}%, чёрные {black}%' },
  'Thinking…': { uk: 'Думає…', ru: 'Думает…' },
  'The engine made this move': { uk: 'Цей хід зробив рушій', ru: 'Этот ход сделал движок' },
  'White {n}%': { uk: 'Білі {n}%', ru: 'Белые {n}%' },
  'Black {n}%': { uk: 'Чорні {n}%', ru: 'Чёрные {n}%' },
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

export function text(key: string, values: Record<string, string> = {}): string {
  const lang = window.aiko?.lang === 'uk' || window.aiko?.lang === 'ru' ? window.aiko.lang : 'en';
  const raw = lang === 'en' ? (ENGLISH[key] ?? key) : (WORDS[key]?.[lang] ?? ENGLISH[key] ?? key);
  return raw.replace(/\{(\w+)\}/g, (_, name: string) => values[name] ?? '');
}
