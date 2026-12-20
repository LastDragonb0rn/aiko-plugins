/**
 * The page's small settings (the sound switch, the name typed at the lobby).
 *
 * The app shows plugin pages in a sandboxed frame with no same origin, where
 * merely reading `localStorage` throws (aisuka M206). So a page never touches
 * it directly: these keep a value for the visit in memory, through the app
 * (`aiko.kept` / `aiko.keep`, aisuka M325) so it outlives the page, and on
 * disk where the frame allows it.
 */
const kept = new Map<string, string>();

/** The app's side (aisuka M325): settings it kept for this page, and how to keep more. */
interface AppKeep {
  kept?: Record<string, string>;
  keep?: (key: string, value: string) => void;
}
const app = (): AppKeep => ((globalThis as { aiko?: AppKeep }).aiko ?? {}) as AppKeep;

function disk(): Storage | null {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null;
  }
}

export function recall(key: string): string | null {
  if (kept.has(key)) return kept.get(key)!;
  const fromApp = app().kept?.[key];
  if (typeof fromApp === 'string') return fromApp;
  try {
    return disk()?.getItem(key) ?? null;
  } catch {
    return null;
  }
}

export function keep(key: string, value: string): void {
  kept.set(key, value);
  try {
    app().keep?.(key, value);
  } catch {
    // An older app: no keeping through it.
  }
  try {
    disk()?.setItem(key, value);
  } catch {
    // A sandboxed frame: the value lives for this visit only.
  }
}
