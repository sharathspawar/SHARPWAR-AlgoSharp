import clsx from 'clsx';
import { fmtAsOf, fmtPct, fmtPrice, latestAsOf, useNseIndices } from '../lib/nse';

// NSE live index names (as returned by cm_get_live_indices).
// Non-NSE instruments (SENSEX, S&P 500, gold, crude, USD/INR, BTC) have no data
// source yet, so they are not shown rather than shown with made-up numbers.
const INDEX_NAMES = [
  'NIFTY 50',
  'NIFTY BANK',
  'NIFTY FIN SERVICE',
  'NIFTY NEXT 50',
  'NIFTY MID SELECT',
  'NIFTY MIDCAP 100',
  'NIFTY SMLCAP 100',
  'NIFTY IT',
  'INDIA VIX',
];

const GlobalMarkets = () => {
  const { data, isPending, isError } = useNseIndices(INDEX_NAMES);
  const indices = data?.indices ?? [];
  const asOf = fmtAsOf(latestAsOf(indices));

  return (
    <div className="h-8 border-b border-border-dark bg-primary-bg flex items-center shrink-0">
      <div className="flex-1 min-w-0 overflow-x-auto whitespace-nowrap px-4">
        <div className="flex space-x-8">
          {isPending && <span className="text-[11px] text-text-muted">Loading NSE indices…</span>}
          {isError && !data && <span className="text-[11px] text-loss-red">NSE indices unavailable</span>}
          {indices.map(t => {
            const up = (t.pct_change ?? 0) >= 0;
            return (
              <div key={t.name} className="flex items-center space-x-3 text-[11px] select-none">
                <span className="text-text-muted font-sans font-bold">{t.name}</span>
                <span className="font-number text-text-primary">{fmtPrice(t.last)}</span>
                <span className={clsx('font-number font-bold', up ? 'text-gain-green' : 'text-loss-red')}>
                  {fmtPct(t.pct_change)}
                </span>
              </div>
            );
          })}
        </div>
      </div>
      <div
        className="shrink-0 px-3 h-full flex items-center border-l border-border-dark text-[10px] text-text-muted font-bold uppercase tracking-wide"
        title="NSE public feed, delayed 1-5 minutes. Not for trading decisions."
      >
        NSE · delayed{asOf ? ` · ${asOf}` : ''}
        {isError && data && <span className="ml-2 text-loss-red normal-case">(refresh failed)</span>}
      </div>
    </div>
  );
};

export default GlobalMarkets;
