/**
 * The page's small settings (the sound switch, the name typed at the lobby).
 *
 * The app shows plugin pages in a sandboxed frame with no same origin, where
 * merely reading `localStorage` throws (aisuka M206). So a page never touches
 * it directly: these keep a value for the visit in memory and on disk where
 * the frame allows it.
 */
const kept = new Map<string, string>();

function disk(): Storage | null {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null;
  }
}

export function recall(key: string): string | null {
  if (kept.has(key)) return kept.get(key)!;
  try {
    return disk()?.getItem(key) ?? null;
  } catch {
    return null;
  }
}

export function keep(key: string, value: string): void {
  kept.set(key, value);
  try {
    disk()?.setItem(key, value);
  } catch {
    // A sandboxed frame: the value lives for this visit only.
  }
}
