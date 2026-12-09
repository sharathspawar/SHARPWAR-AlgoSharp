# AlgoSharp: task sheet for continuation

*Last updated: 8 Dec 2026 (end of day).* Update this file as tasks move.

## Where things stand
- **`master`** has everything from PRs #1–#13 (merged 8 Dec):
  - the NSE data service
  - SEBI-compliant Kite exits and kill switch
  - the real backtester
  - paper trading
  - the event filter
  - the research knowledge base, the ML and long-term studies, the momentum paper portfolio, the monthly report and the NSE news watcher

  The old root bot is retired; it remains in history.
- **PR #14 is open** (`feature/cross-platform-setup` → `master`). It's the shareable release: the `algosharp.py` launcher, the Settings screen, the `LIVE_TRADING_ENABLED` master switch, the MIT LICENSE, the README and cross-OS CI. A fresh clone installs and passes 143 tests on Linux.
- **The repo is private.** Sharath makes it public himself when ready.
- **Paper portfolio** (long-term momentum, ₹1L) started 8 Dec 2026 from the 30 Nov signal. The ledger is in `research/ml/data/paper_longterm.json` (local only).

## Next tasks (in order)
| # | Task | Notes |
|---|---|---|
| 1 | **Check PR #14's CI on Windows and macOS**, fix any failures, then merge | Only Linux was tested locally. Watch the Windows paths (`.venv\Scripts`, `npm.cmd`) and the package wheels on macOS. |
| 2 | **Volume bars on the charts** | Asked on 8 Dec ("where is market volume?"). Candles already carry volume; add a histogram series under each chart (NSE daily + Angel intraday). |
| 3 | **Connect Angel One** once the account is active (~10 Dec) | Sharath enters the keys in Settings (gear icon). Then verify the first real login, the intraday candles, live ticks and paper trading during market hours (09:15–15:30 IST). |
| 4 | **Monthly paper rebalance** after each month-end | `python algosharp.py report`, then `python algosharp.py rebalance`. First one after 31 Dec 2026. Compare against the Nifty 50 fund in the report. |
| 5 | **Make the repo public** (Sharath's decision) | Before that: add GitHub topics (nse, algorithmic-trading, backtesting, india, fastapi, react, paper-trading, quant) and a social preview image. |
| 6 | API login for the app | The local API has no user login; it relies on binding to 127.0.0.1 plus the origin guard. Needed before any non-local hosting. |
| 7 | Replace the remaining mock panels | Options chain, macro view, time & sales: show real data or a clear "not connected" state. |
| 8 | Fix the stale universe tickers | TATAMOTORS (demerged), ZOMATO (now ETERNAL), GARDENREACH (GRSE) in `apex_terminal/app/core/trading_config.py`. Verify the new symbols at Angel first. |

## Later / research
- Point-in-time NIFTY 100/200 membership, to remove survivorship bias from the long-term backtests.
- A legitimate source of historical quarterly results, so the results check can be backtested. Option: the DalalOS free tier; needs Sharath's API key in `.env`.
- Re-run the intraday experiments on Angel's longer history; score ≥ 100 held to the close was a lead only (+48 bp, n = 247).
- Rework AlgoSharpCore's score. Ingredients measured on 8 Dec: none has a reliable edge; several point the wrong way (docs/experiments).
- Real Kite account test: register a static IP first (docs/KITE_ORDERS.md), then one small manual exit, watched.

## Decisions already made (don't re-ask)
- **Trading style:** long-term/monthly, not intraday. Intraday AlgoSharpCore has no edge (docs/experiments).
- **Order placement:** orders are placed **by hand** in Kite for the monthly strategy, so there's no static IP or API subscription needed (zero budget).
- **Data:**
  - Angel One for data; Kite for orders.
  - Yahoo for research, personal use only, never committed.
  - **NSE MCP data must never be used for model training** (NSE terms).
- **News:** NSE's official RSS feeds, polled politely; keyword flags; no paid news API.
- **License and visibility:** MIT; repo private until Sharath decides.
- **Safety defaults:**
  - paper-only by default
  - real orders only with `LIVE_TRADING_ENABLED=true` plus the confirmation phrase
  - exits are never blocked

## How to resume
```bash
git checkout master && git pull
python algosharp.py setup      # first time on a machine
python algosharp.py doctor     # check the install
python algosharp.py test       # 143 offline tests + dashboard build
python algosharp.py start      # http://127.0.0.1:8000
```
Key docs:
- `docs/research/README.md`: lessons and roadmap
- `docs/experiments/`: every result
- `docs/KITE_ORDERS.md`: real-order setup
- `research/ml/MONTHLY_ROUTINE.md`: the monthly routine
