/**
 * Intraday chart data from Angel One (via the backend's /api/v1/intraday routes).
 * Candle times are Unix seconds (UTC); charts shift them to IST for display.
 */
import { useQuery } from '@tanstack/react-query';
import { API_BASE, NseHttpError } from './nse';

export interface IntradayStatus {
  configured: boolean;
  connected: boolean;
  ticks_live: boolean;
  last_error: string | null;
  intervals: string[];
}

export interface IntradayCandle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
}

/** lightweight-charts shows timestamps as UTC; shifting by +5:30 makes the axis read IST. */
export const IST_OFFSET_S = 19_800;

const SESSION_OPEN_S = 9 * 3600 + 15 * 60; // 09:15 IST

/**
 * Start of the candle containing `istSeconds` (a Unix time already shifted to IST).
 * Buckets are aligned to the 09:15 session open, as Angel's candles are
 * (30m candles are 09:15, 09:45, …; 1h are 09:15, 10:15, …).
 */
export function bucketStart(istSeconds: number, intervalS: number): number {
  const day = Math.floor(istSeconds / 86_400) * 86_400;
  const open = day + SESSION_OPEN_S;
  if (istSeconds < open || intervalS < 60) return Math.floor(istSeconds / intervalS) * intervalS;
  return open + Math.floor((istSeconds - open) / intervalS) * intervalS;
}

async function getJson<T>(path: string, params: Record<string, string> = {}): Promise<T> {
  const url = new URL(`${API_BASE}/api/v1/intraday/${path}`, window.location.href);
  Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
  const res = await fetch(url);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* non-JSON */
    }
    throw new NseHttpError(res.status, typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return res.json() as Promise<T>;
}

export const useIntradayStatus = () =>
  useQuery({
    queryKey: ['intraday', 'status'],
    queryFn: () => getJson<IntradayStatus>('status'),
    refetchInterval: 30_000,
  });

export const useIntradayCandles = (symbol: string, interval: string | undefined, enabled: boolean) =>
  useQuery({
    queryKey: ['intraday', 'candles', symbol, interval],
    queryFn: () => getJson<{ candles: IntradayCandle[] }>('candles', { symbol, interval: interval! }),
    enabled: enabled && !!interval && symbol.length > 0,
    // Live ticks keep the last candle current; refetch occasionally to pick up Angel's final values.
    refetchInterval: 5 * 60_000,
    refetchOnWindowFocus: false,
    retry: (count, err) => !(err instanceof NseHttpError && [404, 422, 503].includes(err.status)) && count < 1,
  });

/** Ask the backend to stream ticks for this symbol. Best effort. */
export async function subscribeTicks(symbol: string): Promise<void> {
  try {
    await fetch(`${API_BASE}/api/v1/intraday/subscribe?symbol=${encodeURIComponent(symbol)}`, { method: 'POST' });
  } catch {
    /* charts still work from candles */
  }
}
