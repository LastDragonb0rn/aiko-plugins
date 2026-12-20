/** The page's few words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`). */
import { VIEW_WORDS } from '../../_table/view.ts';

const WORDS: Record<string, { uk: string; ru: string; es: string; ja: string }> = {
  'Your move': { uk: 'Ваш хід', ru: 'Ваш ход', es: 'Su turno', ja: 'あなたの番です' },
  'Your move: you must take': { uk: 'Ваш хід: треба бити', ru: 'Ваш ход: нужно бить', es: 'Su turno: debe capturar', ja: 'あなたの番です：取らなければなりません' },
  'Animations: on': { uk: 'Анімації: увімк.', ru: 'Анимации: вкл.', es: 'Animaciones: sí', ja: 'アニメーション：オン' },
  'Animations: off': { uk: 'Анімації: вимк.', ru: 'Анимации: выкл.', es: 'Animaciones: no', ja: 'アニメーション：オフ' },
  'Sound: on': { uk: 'Звук: увімк.', ru: 'Звук: вкл.', es: 'Sonido: sí', ja: 'サウンド：オン' },
  'Sound: off': { uk: 'Звук: вимк.', ru: 'Звук: выкл.', es: 'Sonido: no', ja: 'サウンド：オフ' },
  'Thinking…': { uk: 'Думає…', ru: 'Думает…', es: 'Pensando…', ja: '考えています…' },
  'The engine made this move': { uk: 'Цей хід зробив рушій', ru: 'Этот ход сделал движок', es: 'Esta jugada la hizo el motor', ja: 'この手はエンジンが指しました' },
  'she won': { uk: 'Ви програли', ru: 'Вы проиграли', es: 'Ha perdido', ja: 'あなたの負けです' },
  'the person won': { uk: 'Ви виграли!', ru: 'Вы выиграли!', es: '¡Ha ganado!', ja: 'あなたの勝ちです！' },
  draw: { uk: 'Нічия', ru: 'Ничья', es: 'Tablas', ja: '引き分け' },
  'she won (the person resigned)': { uk: 'Ви здалися', ru: 'Вы сдались', es: 'Se ha rendido', ja: '投了しました' },
  'New game: I play white': { uk: 'Нова гра: я білими', ru: 'Новая игра: я белыми', es: 'Nueva partida: juego con blancas', ja: '新しいゲーム：私が白' },
  'New game: I play black': { uk: 'Нова гра: я чорними', ru: 'Новая игра: я чёрными', es: 'Nueva partida: juego con negras', ja: '新しいゲーム：私が黒' },
  // The «who is winning» bar and the flat board (roadmap 6.5.7).
  'Pieces left: yours {mine}, hers {theirs}': { uk: 'Шашок лишилося: ваших {mine}, її {theirs}', ru: 'Шашек осталось: ваших {mine}, её {theirs}', es: 'Piezas restantes: suyas {mine}, de ella {theirs}', ja: '残りの駒：あなた {mine}、相手 {theirs}' },
  'Your move: tap a piece, then a lit square': { uk: 'Ваш хід: торкніться шашки, потім підсвіченої клітинки', ru: 'Ваш ход: коснитесь шашки, потом подсвеченной клетки', es: 'Su turno: toque una pieza y luego una casilla marcada', ja: 'あなたの番です：駒をタップしてから、印のあるマスをタップしてください' },
  'Your move: you must take; tap a piece, then a lit square': { uk: 'Ваш хід: треба бити; торкніться шашки, потім підсвіченої клітинки', ru: 'Ваш ход: нужно бить; коснитесь шашки, потом подсвеченной клетки', es: 'Su turno: debe capturar; toque una pieza y luego una casilla marcada', ja: 'あなたの番です：取らなければなりません。駒をタップしてから、印のあるマスをタップしてください' },
  ...VIEW_WORDS,
};

const ENGLISH: Record<string, string> = {
  'she won': 'You lost',
  'the person won': 'You won!',
  draw: 'Draw',
  'she won (the person resigned)': 'You resigned',
};

export const KEYS = [...Object.keys(WORDS)];

export function text(
  key: string,
  lang: string | undefined | Record<string, string | number> = (globalThis as { aiko?: { lang?: string } }).aiko?.lang,
  values: Record<string, string | number> = {}
): string {
  // `text(key, values)` too, as the shared table code calls it.
  if (lang && typeof lang === 'object') {
    values = lang;
    lang = (globalThis as { aiko?: { lang?: string } }).aiko?.lang;
  }
  const l = lang === 'uk' || lang === 'ru' || lang === 'es' || lang === 'ja' ? lang : 'en';
  const raw = l === 'en' ? (ENGLISH[key] ?? key) : (WORDS[key]?.[l] ?? ENGLISH[key] ?? key);
  return raw.replace(/\{(\w+)\}/g, (_, name: string) => String(values[name] ?? ''));
}
