"""
Backtest a strategy over candle files (one CSV per symbol) and aggregate the results.

Files: <dir>/<SYMBOL>_5m.csv and <dir>/<SYMBOL>_1d.csv (columns: index time, open, high,
low, close, volume; naive IST), plus <dir>/NIFTY50_1d.csv. research/ml/fetch_intraday.py
writes this layout.

Usage (from apex_terminal/):
  python scripts/backtest_files.py ../research/ml/data/intraday --strategy algosharp_core \
      --capital 10000 --leverage 5 --slippage-bps 3 --out /tmp/bt.json
"""
import argparse
import asyncio
import json
import pathlib
import sys
import time
from collections import Counter

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.services.backtest.engine import BacktestConfig, trades_as_dicts  # noqa: E402
from app.services.backtest.runner import INTERVAL_SECONDS, run_backtest  # noqa: E402
from app.services.events.calendar import EventCalendar  # noqa: E402


def read(path: pathlib.Path) -> pd.DataFrame:
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    return df[["open", "high", "low", "close", "volume"]].astype(float).sort_index()


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("--strategy", default="algosharp_core")
    ap.add_argument("--interval", default="5m")
    ap.add_argument("--capital", type=float, default=10_000)
    ap.add_argument("--leverage", type=float, default=5)
    ap.add_argument("--slippage-bps", type=float, default=3)
    ap.add_argument("--product", default="MIS")
    ap.add_argument("--symbols", nargs="*")
    ap.add_argument("--events", choices=["none", "macro", "results", "both"], default="none",
                    help="block new entries on scheduled event days (app/services/events/calendar.py)")
    ap.add_argument("--results-path", help="JSON {SYMBOL: [iso datetimes]} of company results dates")
    ap.add_argument("--strategy-config", default="{}", help='JSON, e.g. {"score_threshold": 80}')
    ap.add_argument("--out")
    args = ap.parse_args()

    d = pathlib.Path(args.data_dir)
    nifty = read(d / "NIFTY50_1d.csv") if (d / "NIFTY50_1d.csv").exists() else None
    symbols = args.symbols or sorted(p.name.split("_")[0] for p in d.glob(f"*_{args.interval}.csv"))
    cfg = BacktestConfig(initial_capital=args.capital, product=args.product, slippage_bps=args.slippage_bps,
                         leverage=args.leverage, bar_seconds=INTERVAL_SECONDS[args.interval])
    calendar = None
    if args.events != "none":
        calendar = EventCalendar.load(results_path=args.results_path,
                                      use_macro=args.events in ("macro", "both"),
                                      use_results=args.events in ("results", "both"))
        print("event calendar:", calendar.summary())
    per_symbol, all_trades, curves = {}, [], {}
    t0 = time.time()
    for s in symbols:
        bars = read(d / f"{s}_{args.interval}.csv")
        daily = read(d / f"{s}_1d.csv")
        out = await run_backtest(args.strategy, s, bars, cfg, {"capital": args.capital, **json.loads(args.strategy_config)}, daily, nifty, calendar)
        per_symbol[s] = out.metrics
        all_trades += trades_as_dicts(out.trades)
        curves[s] = out.equity_curve
        m = out.metrics
        print(f"{s:12s} trades {m['total_trades']:3d}  net ₹{m['net_pnl']:9.2f}  gross ₹{m['gross_pnl']:9.2f}  "
              f"charges ₹{m['charges']:8.2f}  win {m['win_rate_pct']:5.1f}%  ({time.time() - t0:.0f}s)", flush=True)

    net = [t["net_pnl"] for t in all_trades]
    gross = [t["gross_pnl"] for t in all_trades]
    wins = [x for x in net if x > 0]
    losses = [x for x in net if x <= 0]
    notional = [t["entry_price"] * t["qty"] for t in all_trades]
    # Portfolio view: each symbol runs on its own ₹capital sleeve; sum the sleeves.
    eq = pd.concat(curves, axis=1).ffill().bfill().sum(axis=1)
    daily = eq.groupby(eq.index.normalize()).last()
    rets = daily.pct_change().dropna()
    summary = {
        "strategy": args.strategy, "symbols": len(symbols), "interval": args.interval,
        "period": [str(min(c.index.min() for c in curves.values())), str(max(c.index.max() for c in curves.values()))],
        "capital_per_symbol": args.capital, "leverage": args.leverage, "slippage_bps": args.slippage_bps,
        "events": args.events,
        "strategy_config": json.loads(args.strategy_config),
        "entries_blocked_by_events": sum(m.get("entries_blocked_by_events", 0) for m in per_symbol.values()),
        "trades": len(all_trades),
        "longs": sum(t["direction"] == "LONG" for t in all_trades),
        "shorts": sum(t["direction"] == "SHORT" for t in all_trades),
        "win_rate_pct": round(100 * len(wins) / len(net), 2) if net else 0,
        "profit_factor": round(sum(wins) / abs(sum(losses)), 3) if losses and sum(losses) else None,
        "gross_pnl": round(sum(gross), 2),
        "charges": round(sum(t["charges"] for t in all_trades), 2),
        "net_pnl": round(sum(net), 2),
        "return_on_total_capital_pct": round(100 * sum(net) / (args.capital * len(symbols)), 3),
        "avg_net_per_trade": round(sum(net) / len(net), 2) if net else 0,
        "gross_edge_bp_per_trade": round(1e4 * sum(gross) / sum(notional), 2) if notional else 0,
        "cost_bp_per_trade": round(1e4 * sum(t["charges"] for t in all_trades) / sum(notional), 2) if notional else 0,
        "portfolio_daily_sharpe_annualised": round(float(rets.mean() / rets.std() * 250 ** 0.5), 3) if rets.std() > 0 else None,
        "portfolio_max_drawdown_pct": round(100 * float((eq / eq.cummax() - 1).min()), 3),
        "exit_reasons": dict(Counter(t["exit_reason"].split(" ")[0] for t in all_trades)),
        "avg_bars_held": round(sum(t["bars_held"] for t in all_trades) / len(all_trades), 2) if all_trades else 0,
        "runtime_s": round(time.time() - t0),
    }
    print(json.dumps(summary, indent=1))
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps({"summary": summary, "per_symbol": per_symbol,
                                                      "trades": all_trades}, indent=1, default=str))


if __name__ == "__main__":
    asyncio.run(main())
