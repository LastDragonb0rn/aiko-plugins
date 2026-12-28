/** The page's few words in English, Ukrainian, Russian, Spanish and Japanese (`aiko.lang`). */
import { VIEW_WORDS } from '../../_table/view.ts';
import { CHARACTER_NAMES, LOBBY } from '../../_table/words.ts';

const WORDS: Record<string, { uk: string; ru: string; es: string; ja: string }> = {
  'Your move': { uk: 'Ваш хід', ru: 'Ваш ход', es: 'Su turno', ja: 'あなたの番です' },
  'Check! Your move': { uk: 'Шах! Ваш хід', ru: 'Шах! Ваш ход', es: '¡Jaque! Su turno', ja: '王手！あなたの番です' },
  'Thinking…': { uk: 'Думає…', ru: 'Думает…', es: 'Pensando…', ja: '考えています…' },
  'The engine made this move': { uk: 'Цей хід зробив рушій', ru: 'Этот ход сделал движок', es: 'Esta jugada la hizo el motor', ja: 'この手はエンジンが指しました' },
  'she won': { uk: 'Ви програли', ru: 'Вы проиграли', es: 'Ha perdido', ja: 'あなたの負けです' },
  'the person won': { uk: 'Ви виграли!', ru: 'Вы выиграли!', es: '¡Ha ganado!', ja: 'あなたの勝ちです！' },
  draw: { uk: 'Нічия', ru: 'Ничья', es: 'Tablas', ja: '引き分け' },
  // A bare «Draw» read as a missed checkmate (owner, 2026-12-22): it says why.
  'draw: stalemate': { uk: 'Нічия: пат. Ходити нікуди, але шаху королю немає', ru: 'Ничья: пат. Ходить некуда, но шаха королю нет', es: 'Tablas por ahogado: no hay jugadas, pero el rey no está en jaque', ja: '引き分け（ステイルメイト）：動かせる手がなく、王手でもありません' },
  'draw: material': { uk: 'Нічия: фігур замало, щоб поставити мат', ru: 'Ничья: фигур не хватает, чтобы поставить мат', es: 'Tablas: no quedan piezas suficientes para dar mate', ja: '引き分け：詰みにできる駒が残っていません' },
  'she won (the person resigned)': { uk: 'Ви здалися', ru: 'Вы сдались', es: 'Se ha rendido', ja: '投了しました' },
  // The buttons under the board (chess 2.0).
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
  // The players' rows and the move list.
  You: { uk: 'Ви', ru: 'Вы', es: 'Usted', ja: 'あなた' },
  Companion: { uk: 'Компаньйон', ru: 'Компаньон', es: 'Compañía', ja: 'パートナー' },
  Moves: { uk: 'Ходи', ru: 'Ходы', es: 'Jugadas', ja: '棋譜' },
  ...Object.fromEntries(CHARACTER_NAMES.map((name) => [name, LOBBY[name]])),
  // The «who is winning» bar.
  'Chance of winning: yours {mine}%, hers {theirs}%': { uk: 'Шанс на перемогу: ваш {mine}%, її {theirs}%', ru: 'Шанс на победу: ваш {mine}%, её {theirs}%', es: 'Probabilidad de ganar: suya {mine} %, de ella {theirs} %', ja: '勝つ見込み：あなた {mine}%、相手 {theirs}%' },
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
