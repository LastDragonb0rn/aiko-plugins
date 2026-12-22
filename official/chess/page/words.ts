/** The page's few words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`). */
import { VIEW_WORDS } from '../../_table/view.ts';

const WORDS: Record<string, { uk: string; ru: string; es: string; ja: string }> = {
  'Your move': { uk: 'Ваш хід', ru: 'Ваш ход', es: 'Su turno', ja: 'あなたの番です' },
  'Check! Your move': { uk: 'Шах! Ваш хід', ru: 'Шах! Ваш ход', es: '¡Jaque! Su turno', ja: '王手！あなたの番です' },
  'Animations: on': { uk: 'Анімації: увімк.', ru: 'Анимации: вкл.', es: 'Animaciones: sí', ja: 'アニメーション：オン' },
  'Animations: off': { uk: 'Анімації: вимк.', ru: 'Анимации: выкл.', es: 'Animaciones: no', ja: 'アニメーション：オフ' },
  'Sound: on': { uk: 'Звук: увімк.', ru: 'Звук: вкл.', es: 'Sonido: sí', ja: 'サウンド：オン' },
  'Sound: off': { uk: 'Звук: вимк.', ru: 'Звук: выкл.', es: 'Sonido: no', ja: 'サウンド：オフ' },
  'Who is winning: on': { uk: 'Хто виграє: увімк.', ru: 'Кто выигрывает: вкл.', es: 'Quién va ganando: sí', ja: '形勢表示：オン' },
  'Who is winning: off': { uk: 'Хто виграє: вимк.', ru: 'Кто выигрывает: выкл.', es: 'Quién va ganando: no', ja: '形勢表示：オフ' },
  'White {white}%, black {black}%': { uk: 'Білі {white}%, чорні {black}%', ru: 'Белые {white}%, чёрные {black}%', es: 'Blancas {white} %, negras {black} %', ja: '白 {white}%、黒 {black}%' },
  'Thinking…': { uk: 'Думає…', ru: 'Думает…', es: 'Pensando…', ja: '考えています…' },
  'The engine made this move': { uk: 'Цей хід зробив рушій', ru: 'Этот ход сделал движок', es: 'Esta jugada la hizo el motor', ja: 'この手はエンジンが指しました' },
  'White {n}%': { uk: 'Білі {n}%', ru: 'Белые {n}%', es: 'Blancas {n} %', ja: '白 {n}%' },
  'Black {n}%': { uk: 'Чорні {n}%', ru: 'Чёрные {n}%', es: 'Negras {n} %', ja: '黒 {n}%' },
  'she won': { uk: 'Ви програли', ru: 'Вы проиграли', es: 'Ha perdido', ja: 'あなたの負けです' },
  'the person won': { uk: 'Ви виграли!', ru: 'Вы выиграли!', es: '¡Ha ganado!', ja: 'あなたの勝ちです！' },
  draw: { uk: 'Нічия', ru: 'Ничья', es: 'Tablas', ja: '引き分け' },
  // A bare «Draw» read as a missed checkmate (owner, 2026-12-22): it says why.
  'draw: stalemate': { uk: 'Нічия: пат. Ходити нікуди, але шаху королю немає', ru: 'Ничья: пат. Ходить некуда, но шаха королю нет', es: 'Tablas por ahogado: no hay jugadas, pero el rey no está en jaque', ja: '引き分け（ステイルメイト）：動かせる手がなく、王手でもありません' },
  'draw: material': { uk: 'Нічия: фігур замало, щоб поставити мат', ru: 'Ничья: фигур не хватает, чтобы поставить мат', es: 'Tablas: no quedan piezas suficientes para dar mate', ja: '引き分け：詰みにできる駒が残っていません' },
  'Turn the board': { uk: 'Повернути дошку', ru: 'Повернуть доску', es: 'Girar el tablero', ja: '盤を回す' },
  'Pin this view': { uk: 'Закріпити вигляд', ru: 'Закрепить вид', es: 'Fijar esta vista', ja: 'この向きで固定' },
  'she won (the person resigned)': { uk: 'Ви здалися', ru: 'Вы сдались', es: 'Se ha rendido', ja: '投了しました' },
  'New game: I play white': { uk: 'Нова гра: я білими', ru: 'Новая игра: я белыми', es: 'Nueva partida: juego con blancas', ja: '新しいゲーム：私が白' },
  'New game: I play black': { uk: 'Нова гра: я чорними', ru: 'Новая игра: я чёрными', es: 'Nueva partida: juego con negras', ja: '新しいゲーム：私が黒' },
  // The flat board and its bar under the hint (roadmap 6.5.7).
  'Chance of winning: yours {mine}%, hers {theirs}%': { uk: 'Шанс на перемогу: ваш {mine}%, її {theirs}%', ru: 'Шанс на победу: ваш {mine}%, её {theirs}%', es: 'Probabilidad de ganar: suya {mine} %, de ella {theirs} %', ja: '勝つ見込み：あなた {mine}%、相手 {theirs}%' },
  'Your move: tap a piece, then a lit square': { uk: 'Ваш хід: торкніться фігури, потім підсвіченої клітинки', ru: 'Ваш ход: коснитесь фигуры, потом подсвеченной клетки', es: 'Su turno: toque una pieza y luego una casilla marcada', ja: 'あなたの番です：駒をタップしてから、印のあるマスをタップしてください' },
  'Check! Tap a piece, then a lit square': { uk: 'Шах! Торкніться фігури, потім підсвіченої клітинки', ru: 'Шах! Коснитесь фигуры, потом подсвеченной клетки', es: '¡Jaque! Toque una pieza y luego una casilla marcada', ja: '王手！駒をタップしてから、印のあるマスをタップしてください' },
  ...VIEW_WORDS,
};

const ENGLISH: Record<string, string> = {
  'she won': 'You lost',
  'the person won': 'You won!',
  draw: 'Draw',
  'draw: stalemate': 'Draw by stalemate: no move left, but the king is not in check',
  'draw: material': 'Draw: too few pieces left to checkmate',
  'she won (the person resigned)': 'You resigned',
};

/** The end of the game as the page says it; `why` is the plugin's reason for a draw. */
export function resultKey(result: string, why?: string): string {
  return result === 'draw' && why ? `draw: ${why}` : result;
}

export function text(key: string, values: Record<string, string> = {}): string {
  const asked = window.aiko?.lang;
  const lang = asked === 'uk' || asked === 'ru' || asked === 'es' || asked === 'ja' ? asked : 'en';
  const raw = lang === 'en' ? (ENGLISH[key] ?? key) : (WORDS[key]?.[lang] ?? ENGLISH[key] ?? key);
  return raw.replace(/\{(\w+)\}/g, (_, name: string) => values[name] ?? '');
}
