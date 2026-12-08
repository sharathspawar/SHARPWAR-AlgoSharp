/**
 * NSE public market data, via the backend's /api/v1/nse routes.
 *
 * Display only. NSE's public feed is delayed 1-5 minutes and daily history is
 * end-of-day and NOT adjusted for splits / bonuses. Never use these values to
 * price or trigger an order.
 */
import { keepPreviousData, useQuery } from '@tanstack/react-query';

/**
 * Backend address. In development (Vite on :5173) the backend runs separately on :8000; in the
 * built app the backend serves this page itself, so API calls go to the same origin ('').
 */
export const API_BASE: string =
  import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : '');

/** WebSocket URL for the backend's live feed, derived from API_BASE or the page's own address. */
export const wsUrl = (path = '/ws'): string => {
  if (API_BASE) return API_BASE.replace(/^http/, 'ws') + path;
  return `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}${path}`;
};

const POLL_MS = 60_000; // NSE refreshes quotes/indices every ~1 min, movers every 5 min

export interface NseQuote {
  symbol: string;
  kind: 'stock' | 'index';
  ltp: number;
  open: number | null;
  high: number | null;
  low: number | null;
  prev_close: number | null;
  change: number | null;
  pct_change: number | null;
  volume: number | null;
  high_52w: number | null;
  low_52w: number | null;
  as_of: string | null;
}

export interface NseQuotesResponse {
  quotes: NseQuote[];
  errors: Record<string, string>;
}

export interface NseIndexValue {
  name: string;
  group: string;
  last: number;
  prev_close: number | null;
  change: number | null;
  pct_change: number | null;
  as_of: string | null;
}

export interface NseCandle {
  time: string; // YYYY-MM-DD
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
}

export interface NseHistory {
  symbol: string;
  kind: 'stock' | 'index';
  candles: NseCandle[];
}

export interface NseMover {
  symbol: string;
  ltp: number;
  prev_close: number | null;
  pct_change: number;
  volume_label: string | null;
  turnover_label: string | null;
}

export interface NseMovers {
  segment: string;
  gainers: NseMover[];
  losers: NseMover[];
  as_of: string | null;
}

export class NseHttpError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function getJson<T>(path: string, params: Record<string, string | number>): Promise<T> {
  const url = new URL(`${API_BASE}/api/v1/nse/${path}`, window.location.href);
  Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, String(v)));
  const res = await fetch(url);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* non-JSON error body */
    }
    throw new NseHttpError(res.status, typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return res.json() as Promise<T>;
}

/** Don't retry "not found"; retry transient failures once. */
const retry = (count: number, err: unknown) => !(err instanceof NseHttpError && err.status === 404) && count < 1;

export const useNseQuotes = (symbols: string[]) =>
  useQuery({
    queryKey: ['nse', 'quotes', symbols],
    queryFn: () => getJson<NseQuotesResponse>('quotes', { symbols: symbols.join(',') }),
    enabled: symbols.length > 0,
    refetchInterval: POLL_MS,
    placeholderData: keepPreviousData,
    retry,
  });

export const useNseQuote = (symbol: string, enabled = true) =>
  useQuery({
    queryKey: ['nse', 'quote', symbol],
    queryFn: () => getJson<NseQuote>('quote', { symbol }),
    enabled: enabled && symbol.length > 0,
    refetchInterval: POLL_MS,
    retry,
  });

export const useNseIndices = (names: string[]) =>
  useQuery({
    queryKey: ['nse', 'indices', names],
    queryFn: () => getJson<{ indices: NseIndexValue[]; missing: string[] }>('indices', { names: names.join(',') }),
    refetchInterval: POLL_MS,
    placeholderData: keepPreviousData,
    retry,
  });

export const useNseHistory = (symbol: string, months = 12, enabled = true) =>
  useQuery({
    queryKey: ['nse', 'history', symbol, months],
    queryFn: () => getJson<NseHistory>('history', { symbol, months }),
    enabled: enabled && symbol.length > 0,
    staleTime: 30 * 60_000, // end-of-day data
    retry,
  });

export const useNseMovers = (index: string, limit: number) =>
  useQuery({
    queryKey: ['nse', 'movers', index, limit],
    queryFn: () => getJson<NseMovers>('movers', { index, limit }),
    refetchInterval: POLL_MS,
    placeholderData: keepPreviousData,
    retry,
  });

// ---- formatting ---------------------------------------------------------------

const priceFmt = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const fmtPrice = (v: number | null | undefined) => (v == null ? '—' : priceFmt.format(v));

export const fmtPct = (v: number | null | undefined) =>
  v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(2)}%`;

/** "11:22 IST" from an ISO timestamp (the backend sends IST offsets). */
export const fmtAsOf = (iso: string | null | undefined) => {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  const time = d.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'Asia/Kolkata' });
  return `${time} IST`;
};

/** Latest as_of among several values (they are fetched together but stamped separately). */
export const latestAsOf = (values: Array<{ as_of: string | null }>) =>
  values.reduce<string | null>((acc, v) => (v.as_of && (!acc || v.as_of > acc) ? v.as_of : acc), null);
