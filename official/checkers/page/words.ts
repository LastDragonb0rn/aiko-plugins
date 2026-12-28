/** The page's few words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`). */
import { VIEW_WORDS } from '../../_table/view.ts';
import { CHARACTER_NAMES, LOBBY } from '../../_table/words.ts';

const WORDS: Record<string, { uk: string; ru: string; es: string; ja: string }> = {
  'Your move': { uk: 'Ваш хід', ru: 'Ваш ход', es: 'Su turno', ja: 'あなたの番です' },
  'Your move: you must take': { uk: 'Ваш хід: треба бити', ru: 'Ваш ход: нужно бить', es: 'Su turno: debe capturar', ja: 'あなたの番です：取らなければなりません' },
  'Thinking…': { uk: 'Думає…', ru: 'Думает…', es: 'Pensando…', ja: '考えています…' },
  'The engine made this move': { uk: 'Цей хід зробив рушій', ru: 'Этот ход сделал движок', es: 'Esta jugada la hizo el motor', ja: 'この手はエンジンが指しました' },
  'she won': { uk: 'Ви програли', ru: 'Вы проиграли', es: 'Ha perdido', ja: 'あなたの負けです' },
  'the person won': { uk: 'Ви виграли!', ru: 'Вы выиграли!', es: '¡Ha ganado!', ja: 'あなたの勝ちです！' },
  draw: { uk: 'Нічия', ru: 'Ничья', es: 'Tablas', ja: '引き分け' },
  'she won (the person resigned)': { uk: 'Ви здалися', ru: 'Вы сдались', es: 'Se ha rendido', ja: '投了しました' },
  // The buttons under the board and the players' rows (the chess 2.0 look, roadmap 6.3.24).
  'New game': { uk: 'Нова гра', ru: 'Новая игра', es: 'Nueva partida', ja: '新しいゲーム' },
  'Which side do you play?': { uk: 'Якими гратимете?', ru: 'Какими будете играть?', es: '¿Con qué piezas juega?', ja: 'どちらで指しますか？' },
  'The game on the board will end': { uk: 'Поточна партія закінчиться', ru: 'Текущая партия закончится', es: 'La partida actual terminará', ja: '現在の対局は終了します' },
  Resign: { uk: 'Здатися', ru: 'Сдаться', es: 'Rendirse', ja: '投了する' },
  'Resign this game?': { uk: 'Здатися в цій партії?', ru: 'Сдаться в этой партии?', es: '¿Rendirse en esta partida?', ja: 'この対局を投了しますか？' },
  'It will count as your loss': { uk: 'Вам зарахують поразку', ru: 'Вам засчитают поражение', es: 'Contará como una derrota suya', ja: 'あなたの負けになります' },
  'Keep playing': { uk: 'Грати далі', ru: 'Играть дальше', es: 'Seguir jugando', ja: '対局を続ける' },
  White: { uk: 'Білими', ru: 'Белыми', es: 'Blancas', ja: '白' },
  Black: { uk: 'Чорними', ru: 'Чёрными', es: 'Negras', ja: '黒' },
  Turn: { uk: 'Повернути', ru: 'Повернуть', es: 'Girar', ja: '回す' },
  Pin: { uk: 'Закріпити', ru: 'Закрепить', es: 'Fijar', ja: '固定' },
  Settings: { uk: 'Налаштування', ru: 'Настройки', es: 'Ajustes', ja: '設定' },
  Animations: { uk: 'Анімації', ru: 'Анимации', es: 'Animaciones', ja: 'アニメーション' },
  Sound: { uk: 'Звук', ru: 'Звук', es: 'Sonido', ja: 'サウンド' },
  'Who is winning': { uk: 'Хто виграє', ru: 'Кто выигрывает', es: 'Quién va ganando', ja: '形勢表示' },
  You: { uk: 'Ви', ru: 'Вы', es: 'Usted', ja: 'あなた' },
  Companion: { uk: 'Компаньйон', ru: 'Компаньон', es: 'Compañía', ja: 'パートナー' },
  Moves: { uk: 'Ходи', ru: 'Ходы', es: 'Jugadas', ja: '棋譜' },
  ...Object.fromEntries(CHARACTER_NAMES.map((name) => [name, LOBBY[name]])),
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
