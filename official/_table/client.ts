/**
 * Talking to a table (`aiko.sdk.TableGame`): calls and the poll, the lobby,
 * and at a friend's table the companion this person brought, whose moves
 * and news go through their own Core (`aiko.home`).
 *
 * The page's HTML holds the lobby: #lobby with #lobby-form (#name,
 * #with-her-row > #with-her + #with-her-label, #sit), #start, #up, and a
 * #status line.
 */
import { timeLimit, TimedOut } from '../chess/page/loop.ts';
import { keep, recall } from './store.ts';
import { companionToMove, myCompanion, scoreLine, type TableState } from './seats.ts';

export interface Aiko {
  call(request: Record<string, unknown>): Promise<Record<string, unknown>>;
  home?(request: Record<string, unknown>): Promise<Record<string, unknown>>;
  lang: string;
  character?: { body: boolean; orb: string };
  /** Her own VRM, to wear at the table (D147); missing in an older app. */
  avatar?: () => Promise<ArrayBuffer | null>;
  /** `alone`: the person chose «Just the two of us» in the app's Apps screen (N1). */
  table?: { guest: boolean; companion: boolean; alone?: boolean };
}

export interface ClientOptions {
  /** Where the page keeps the person's name: `aiko.<key>.name`. */
  key: string;
  text: (key: string, values?: Record<string, string | number>) => string;
  /** Draw a new state; `before` is the one drawn last. */
  show: (state: TableState, before: TableState | null) => void;
  /** What the companion at home hears when something ends at a friend's table. */
  news?: (before: TableState | null, after: TableState, seat: string) => Record<string, unknown> | null;
  pollMs?: number;
  /** The longest a call to the table is waited on, ms (`CALL_LIMIT_MS`). */
  callLimitMs?: number;
}

/**
 * The longest a call to the table is waited on, ms. A tap is not sent while
 * one is on its way, and the poll waits for its own: a call that never
 * answered held the table for good (aisuka M198, as chess and checkers did).
 */
export const CALL_LIMIT_MS = 15000;
/** How long the ✕'s question «End the game?» stands. */
const ASK_MS = 4000;
/** Her move from this device's Core may take an LLM's thought: longer. */
export const HOME_LIMIT_MS = 60000;

const el = <T extends HTMLElement>(selector: string): T => document.querySelector<T>(selector)!;

export class TableClient {
  current: TableState | null = null;
  private busy = false;
  private deciding = false;
  private stopped = false;
  /** «Just the two of us»: seated with her and started once, so a finished game waits for «New game». */
  private seatedAlone = false;
  private startedAlone = false;
  readonly guest: boolean;
  private readonly aiko: Aiko;
  private readonly options: ClientOptions;

  constructor(aiko: Aiko, options: ClientOptions) {
    this.aiko = aiko;
    this.options = options;
    this.guest = !!aiko.table?.guest;
  }

  /** A call to the table, never waited on past its limit. */
  private call(request: Record<string, unknown>): Promise<Record<string, unknown>> {
    return timeLimit(this.aiko.call(request), this.options.callLimitMs ?? CALL_LIMIT_MS);
  }

  /** A call to this device's own Core, never waited on past its limit. */
  private home(request: Record<string, unknown>): Promise<Record<string, unknown>> {
    return timeLimit(this.aiko.home!(request), HOME_LIMIT_MS);
  }

  /** The host's name, for what the companion hears at home. */
  get host(): string {
    return this.current?.seats.find((s) => s.id === 'owner')?.name ?? '';
  }

  async send(request: Record<string, unknown>): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    try {
      this.take((await this.call(request)) as unknown as TableState);
    } catch (error) {
      // No answer in time: the taps go on and the poll shows where the table is.
      if (!(error instanceof TimedOut)) el('#status').textContent = String((error as Error).message ?? error);
    } finally {
      this.busy = false;
    }
  }

  private take(state: TableState): void {
    const before = this.current;
    this.current = state;
    this.options.show(state, before);
    if (state.error) el('#status').textContent = state.error;
    this.showEngineNote(!!state.engine_moved && state.playing);
    this.drawLobby(state);
    this.drawEnd(state);
    this.sitAlone(state);
    if (this.guest && this.aiko.table?.companion && this.aiko.home) {
      const news = this.options.news?.(before, state, myCompanion(state));
      if (news) void this.home({ ...news, host: this.host }).catch(() => undefined);
      void this.playCompanion(state);
    }
  }

  /**
   * «Just the two of us» (N1): the person came to play with her, so the page
   * seats them both and starts, with no lobby to fill in. Once per page: after
   * a game the lobby's «New game» is theirs to press.
   */
  private sitAlone(state: TableState): void {
    if (this.guest || !this.aiko.table?.alone) return;
    // A game already going (the page loaded again mid-game) counts as started:
    // its end shows «New game», never a lobby hidden for good.
    if (state.playing) {
      this.startedAlone = true;
      return;
    }
    const seated = state.seats.some((s) => s.id === state.me);
    // An empty table after a game here: the game was updated or Core started
    // again and forgot its table. «Just the two of us» seats them again rather
    // than leaving the lobby's name form (M331).
    if (!seated && state.seats.length === 0 && this.seatedAlone) {
      this.seatedAlone = false;
      this.startedAlone = false;
    }
    if (!seated && !this.seatedAlone) {
      this.seatedAlone = true;
      const name = recall(`aiko.${this.options.key}.name`) ?? '';
      void this.sendLater({ op: 'sit', name, companion: true });
    } else if (seated && !this.startedAlone && state.seats.length >= 2) {
      this.startedAlone = true;
      void this.sendLater({ op: 'start' });
    }
  }

  /** «Just the two of us» before its first game starts: the page seats them, not the lobby. */
  private seatingAlone(): boolean {
    return !this.guest && !!this.aiko.table?.alone && !this.startedAlone;
  }

  /** A call made while `take` runs inside another call: waits for that one to finish. */
  private async sendLater(request: Record<string, unknown>): Promise<void> {
    while (this.busy) await new Promise((done) => setTimeout(done, 20));
    await this.send(request);
  }

  /** At a friend's table: her move comes from this device's own Core. */
  private async playCompanion(state: TableState): Promise<void> {
    const seat = companionToMove(state);
    if (!seat || this.deciding || !this.aiko.home) return;
    this.deciding = true;
    try {
      const decided = await this.home({ op: 'decide', seat, view: state.view, legal: state.legal[seat], host: this.host });
      const move = decided.move as Record<string, unknown> | undefined;
      if (move && Object.keys(move).length) await this.send({ op: 'act', seat, ...move });
    } catch {
      // Her Core is away; the next poll asks again.
    } finally {
      this.deciding = false;
    }
  }

  async sit(): Promise<void> {
    const name = (el<HTMLInputElement>('#name').value || '').trim();
    keep(`aiko.${this.options.key}.name`, name);
    const withHer = el<HTMLInputElement>('#with-her').checked;
    let companion: unknown = withHer;
    if (this.guest) {
      companion = null;
      if (withHer && this.aiko.home) {
        try {
          companion = ((await this.home({ op: 'hello' })).companion as Record<string, unknown>) ?? null;
        } catch {
          companion = null;
        }
      }
    }
    await this.send({ op: 'sit', name, companion });
  }

  private wireLobby(): void {
    const { text } = this.options;
    const name = el<HTMLInputElement>('#name');
    name.value = recall(`aiko.${this.options.key}.name`) ?? '';
    name.placeholder = text('Your name');
    el('#with-her-label').textContent = text('With my companion');
    // At a friend's table the person brings a companion only if they chose to in the app.
    el('#with-her-row').hidden = this.guest && !this.aiko.table?.companion;
    el<HTMLInputElement>('#with-her').checked = !this.guest || !!this.aiko.table?.companion;
    el('#sit').textContent = text('Sit down');
    el('#sit').addEventListener('click', () => void this.sit());
    el('#start').addEventListener('click', () => void this.send({ op: 'start' }));
    el('#up').textContent = text('Get up');
    el('#up').addEventListener('click', () => void this.send({ op: 'leave' }));
  }

  /** Said plainly when the engine had to make her move (roadmap 6.5.5: she plays herself). */
  private showEngineNote(on: boolean): void {
    let note = document.querySelector<HTMLElement>('#engine-note');
    if (!note) {
      const status = document.querySelector('#status');
      if (!status) return;
      note = document.createElement('div');
      note.id = 'engine-note';
      note.style.opacity = '0.7';
      note.style.fontSize = '0.85em';
      status.after(note);
    }
    note.textContent = on ? this.options.text('The engine made this move') : '';
  }

  /**
   * The host's ✕ beside the other buttons: ends a game nobody will finish, so a
   * friend can sit down (aisuka M448). The first press asks, alone in its row;
   * without a second one the question goes away. An older Core never says
   * `can_end`, and there is no button.
   */
  private drawEnd(state: TableState): void {
    let button = document.querySelector<HTMLButtonElement>('#end-game');
    if (!button) {
      const tools = document.querySelector<HTMLElement>('.tools');
      if (!state.can_end || !tools) return;
      button = document.createElement('button');
      button.type = 'button';
      button.id = 'end-game';
      button.addEventListener('click', () => {
        const sure = this.endAsked !== undefined;
        this.askEnd(!sure);
        if (sure) void this.sendLater({ op: 'end' });
      });
      tools.prepend(button);
      this.askEnd(false);
    }
    button.hidden = !state.can_end;
    if (!state.can_end && this.endAsked !== undefined) this.askEnd(false);
  }

  private endAsked: ReturnType<typeof setTimeout> | undefined;

  private askEnd(asking: boolean): void {
    clearTimeout(this.endAsked);
    this.endAsked = asking ? setTimeout(() => this.askEnd(false), ASK_MS) : undefined;
    const button = el<HTMLButtonElement>('#end-game');
    button.textContent = asking ? this.options.text('End the game?') : '✕';
    const words = this.options.text(asking ? 'End the game?' : 'End this game');
    button.title = words;
    button.setAttribute('aria-label', words);
    for (const other of button.parentElement?.children ?? []) if (other !== button) (other as HTMLElement).hidden = asking;
  }

  /** The score against her at the top of the lobby (D188); gone when there is none. */
  private showScore(line: string): void {
    const lobby = document.querySelector<HTMLElement>('#lobby');
    if (!lobby) return;
    let score = document.querySelector<HTMLElement>('#score');
    if (!score) {
      score = document.createElement('div');
      score.id = 'score';
      score.style.fontSize = '1.6em';
      score.style.fontWeight = '600';
      score.style.textAlign = 'center';
      score.style.fontVariantNumeric = 'tabular-nums';
      lobby.prepend(score);
    }
    score.textContent = line;
    score.hidden = !line;
  }

  drawLobby(state: TableState): void {
    const { text } = this.options;
    const seated = state.seats.some((s) => s.id === state.me);
    // «Just the two of us» seats them by itself: no lobby flashes while it does (N22).
    el('#lobby').hidden = state.playing || this.seatingAlone();
    if (state.playing) return;
    this.showScore(scoreLine(state, text));
    el('#lobby-form').hidden = seated;
    const start = el<HTMLButtonElement>('#start');
    start.hidden = !seated;
    el('#up').hidden = !seated;
    start.disabled = state.seats.length < 2;
    start.title = state.seats.length < 2 ? text('Two players at least') : '';
    start.textContent = text(state.version > 0 && Object.keys(state.view).length ? 'New game' : 'Start');
  }

  /** Wire the lobby and keep the table fresh, once a second. */
  run(): void {
    this.wireLobby();
    // Until Core answers (a return from the background may take seconds),
    // «Just the two of us» shows no lobby (N22).
    if (this.seatingAlone()) el('#lobby').hidden = true;
    keepHudClear();
    const poll = async (): Promise<void> => {
      if (!this.busy) {
        try {
          const state = (await this.call({ op: 'state' })) as unknown as TableState;
          const now = this.current;
          if (!now || state.version !== now.version || state.waiting.join() !== now.waiting.join()) this.take(state);
          else if (this.guest) void this.playCompanion(state);
        } catch {
          // Core is away for a moment; the next poll tries again.
        }
      }
      if (!this.stopped) setTimeout(() => void poll(), this.options.pollMs ?? 1000);
    };
    void poll();
  }

  /** Stop polling (the tests). */
  stop(): void {
    this.stopped = true;
  }
}

/**
 * The status line ends where the buttons at the top right begin, however wide
 * their words are: in Japanese «サウンド：オン» is wider than the fixed gap
 * left for it, and the hint ran under it (aisuka M238). A hint that stands
 * below the buttons (reversi and nardy on a phone) keeps its full width.
 */
export function keepHudClear(doc: Document | undefined = globalThis.document, win: Window | undefined = globalThis.window): void {
  const hud = doc?.querySelector<HTMLElement>('.hud');
  const tools = doc?.querySelector<HTMLElement>('.tools');
  if (!hud || !tools || !win || typeof tools.getBoundingClientRect !== 'function') return;
  const fit = () => {
    const box = tools.getBoundingClientRect();
    // A page that puts the hint under the buttons on a phone gives it the full width (roadmap 6.5.7).
    const hudTop = typeof (hud as any).getBoundingClientRect === 'function' ? hud.getBoundingClientRect().top : -1;
    if (box.bottom !== undefined && hudTop >= box.bottom) {
      hud.style.right = '';
      return;
    }
    if (box.left > 0) hud.style.right = `${Math.max(16, win.innerWidth - box.left + 8)}px`;
  };
  fit();
  win.addEventListener('resize', fit);
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(fit).observe(tools);
}
