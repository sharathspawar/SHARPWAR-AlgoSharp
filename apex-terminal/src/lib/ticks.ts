/**
 * Live price ticks, delivered straight to subscribers (charts) instead of through
 * React state, so no tick is lost when several symbols tick between renders.
 */
type TickListener = (price: number, timeMs: number) => void;

const listeners = new Map<string, Set<TickListener>>();

const key = (symbol: string) => symbol.trim().toUpperCase().replace(/\s+/g, ' ');

export function emitTick(symbol: string, price: number, timeMs: number) {
  listeners.get(key(symbol))?.forEach(fn => fn(price, timeMs));
}

/** Returns an unsubscribe function. */
export function onTick(symbol: string, fn: TickListener): () => void {
  const k = key(symbol);
  if (!listeners.has(k)) listeners.set(k, new Set());
  listeners.get(k)!.add(fn);
  return () => {
    listeners.get(k)?.delete(fn);
  };
}
