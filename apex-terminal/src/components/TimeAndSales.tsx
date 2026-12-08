/**
 * Time & sales needs a tick-by-tick trade feed from a broker, which is not wired in yet.
 * Shows that plainly rather than invented prints.
 */
const TimeAndSales = () => (
  <div className="flex flex-col h-full bg-surface-bg font-number text-[11px]">
    <div className="grid grid-cols-3 px-2 py-1 border-b border-border-dark text-text-muted font-sans font-bold uppercase text-[9px]">
      <span>Time</span>
      <span className="text-right">Price</span>
      <span className="text-right">Size</span>
    </div>
    <div className="flex-1 flex items-center justify-center px-4 text-center font-sans text-[10px] leading-relaxed text-text-muted">
      No trade feed connected. Time &amp; sales needs a broker tick-by-tick feed (Angel or Kite).
    </div>
  </div>
);

export default TimeAndSales;
