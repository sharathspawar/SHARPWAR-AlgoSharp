# AlgoSharp research knowledge base

*Written 8 Dec 2026.* Four research agents studied the strongest open-source quant-trading projects and the Indian market rules, in parallel and read-only. This page pulls together what we learned and what it means for AlgoSharp.

| Report | What it covers |
|---|---|
| [qlib.md](qlib.md) | **Microsoft Qlib + RD-Agent** (MIT). Architecture, all 158 Alpha158 features with formulas, every model with benchmark results, the TopkDropout strategy and exchange model, rolling retraining, minute-data limits, and a step-by-step plan to load Angel One candles. |
| [ml4t.md](ml4t.md) | **Machine Learning for Algorithmic Trading**, 2nd and 3rd editions (MIT). Chapter by chapter: a 20-strategy menu, a feature catalogue with formulas, validation practice (purged CV, deflated Sharpe, PBO), and a line-by-line review of AlgoSharp's strategy code. |
| [finrl.md](finrl.md) | **FinRL / FinRL-X** (MIT / Apache-2.0). Environments, agents, the ICAIF-2020 ensemble, and known weaknesses. Verdict on reinforcement learning for AlgoSharp. |
| [india-market.md](india-market.md) | **NSE/SEBI/broker facts** with sources. The full cost formula, session times (including the new closing auction), tick sizes, bands, SEBI's retail-algo rules, broker data limits and terms, and NSE data licensing. |

Claims are tagged **UNVERIFIED** where the agents could not confirm them from source. The AlgoSharp bugs listed below were re-checked by hand against the code.

---

## 1. What we learned (the short version)

1. **Costs, turnover and selection bias kill strategies, not model choice.** ML4T and FinRL both show simple baselines matching or beating sophisticated models after costs: equal weight, Ridge, shallow LightGBM, momentum ranking.
2. **Intraday edges are thin in India.** A ₹1 lakh MIS round trip costs **₹82.68 (8.3 bp)** in charges alone, before slippage ([india-market.md §1](india-market.md)). ML4T's 1-minute and 15-minute ML edges did not survive a few bp per leg. Daily and swing horizons are where published evidence says an edge survives. Intraday needs fewer trades with bigger expected moves.
3. **Nothing in AlgoSharp has been tested yet.** The backtester returns hard-coded metrics, and there is no cost model anywhere in the app (§3).
4. **Qlib is the right training framework, but only for daily data at first.** It has no India region, and minute data breaks on hard-coded session times. Its backtester is long-only and carries positions overnight. Use it for features, models and IC evaluation, and write our own P&L with Indian costs.
5. **Don't use reinforcement learning to trade directly.** FinRL's own evidence is unstable results, collapse to buy-and-hold, and unreproducible papers. The only RL use worth a later trial is a daily or weekly allocator across strategies that are already validated.
6. **Data licensing decides the training data source.**
   - **NSE's MCP and website data may not be used to train models.** The NSE MCP disclaimer forbids it, and the website forbids scraping.
   - Kite's terms forbid building databases of its data without permission.
   - **Angel One SmartAPI** (free, personal non-commercial use) is the cleanest route available. Paid NSE NDAL data is the fully licensed route.
7. **SEBI's retail-algo rules (in force since 1 Apr 2026) affect order placement.**
   - Order endpoints need a registered static IP.
   - Kite rejects MARKET/SL-M orders without `market_protection`, and Angel prohibits market and IOC orders for algos.
   - Up to 10 orders per second per exchange segment needs no strategy registration.

## 2. Decisions this leads to

| Decision | Why |
|---|---|
| Train on **Angel One** candles (daily first, then 5-minute). Never on NSE MCP data. | Licensing (§1.6) |
| Keep the research and training stack (Qlib, LightGBM) in its **own environment**, separate from the `apex_terminal` runtime. Exchange only score tables. | Qlib pins a heavy scientific stack and uses multiprocessing ([qlib.md §10.7](qlib.md)) |
| Models produce **signals or filters that feed `StrategyBase`**. They never place orders directly. Every order still goes through `RiskManager` and the kill switch. | Safety; the existing gate stays authoritative |
| Copy code only from **MIT/Apache** projects (Qlib, ML4T, FinRL, RD-Agent, Lean), keeping their notices. **Never copy** from GPL/AGPL projects (freqtrade, backtrader, OpenAlgo). | Licensing |
| No reinforcement learning or deep models until the baselines are validated. | Evidence in ML4T and FinRL |

## 3. AlgoSharp problems found (verified against the code, 8 Dec)

| # | Problem | Where | Severity |
|---|---|---|---|
| 1 | **Exit and kill-switch orders are plain MARKET orders with no `market_protection`.** Under SEBI's rules Kite rejects these, so SL/target exits and KILL ALL would fail on a real account. Angel also bans market orders for algos. | `app/services/position_monitor.py:164`, `app/services/kill_switch.py:101` | **Critical** before any live use |
| 2 | **The backtester returns hard-coded metrics** (`win_rate=0.5, profit_factor=1.5, max_drawdown=5.0, sharpe_ratio=2.1`). It only replays `VWAPCrossover`, fills on the signal bar's close, charges no costs, never books short P&L, and returns `trades=[]`. | `app/services/backtest/engine.py:113-125` | Critical: every backtest number shown is fiction |
| 3 | No transaction-cost model anywhere in the app | `app/` | High |
| 4 | `AlgoSharpCore` reads the wall clock (`datetime.now()`), so it cannot be replayed on history | `app/services/strategy/algosharp_core.py:290, 352` | High (blocks backtesting) |
| 5 | The stagnation exit counts **ticks**, not minutes (`STAGNANT_CHECKS=6`). Trades close about 6 ticks after entry. | `algosharp_core.py:327-332`, `trading_config.py:125` | High |
| 6 | Default `VIX_LEVEL` 18.0 equals `VIX_HIGH_THRESHOLD` 18.0, so every signal is treated as high-VIX. VIX and USD/INR are hand-set constants. | `app/core/trading_config.py:129-130` | Medium |
| 7 | RSI and ATR use `ewm(span=n)`, not Wilder smoothing (α=1/n). Values differ from TradingView/TA-Lib, so the RSI thresholds are mis-calibrated. | `app/services/analysis/indicators.py:13-14, 33` | Medium |
| 8 | VWAP is a cumulative sum over the whole buffer, not anchored to the session | `indicators.py` ([ml4t.md Part 6](ml4t.md)) | Medium |
| 9 | Score weights and the threshold of 60 are untested, and confidence is `score/100`. It can exceed 1 if the score exceeds 100; the agents report a maximum of about 183 (UNVERIFIED). | `algosharp_core.py:418` | Medium |
| 10 | Reported but not yet re-checked: `detect_trend` almost never true; supply/demand touch counting off by one; `_position` never clears after a rejected MARKET order | [ml4t.md Part 6](ml4t.md) | To verify |

## 4. Roadmap (ordered by value)

**P0: safety and honesty (before anything else)**
1. **SEBI-compliant exits.** Use LIMIT orders (or MARKET with `market_protection` on Kite) in `position_monitor` and `kill_switch`. Register a static IP. Add tests. *(india-market.md §3)*
2. **A real backtester.**
   - Replay any `StrategyBase` (including `AlgoSharpCore`) through the same `on_candle`/`on_tick` code, with an **injected clock**.
   - Fill at the **next bar's open**.
   - Book long and short P&L, and mark equity every bar.
   - Report real metrics: Sharpe with its standard error, max drawdown, profit factor, turnover, exposure.
   - Delete the mock metrics. *(ml4t.md improvement 1; 3e ch16)*
3. **Indian cost model** from [india-market.md §1c](india-market.md): brokerage, STT, exchange charge, SEBI fee, stamp duty, GST and DP charges, plus a half-spread estimate and a cost-sensitivity curve. Reject any configuration whose break-even is under about 15 bp per round trip.
4. **Quick fixes:** items 5–9 in §3 (time-based exits, live VIX, Wilder RSI/ATR, session VWAP, capped confidence).

**P1: measure what we have**
5. **Data pipeline.**
   - Backfill daily (then 5-minute) Angel candles for a **broad, point-in-time universe** (NIFTY 200, including delisted names where possible), plus NIFTY 50.
   - Adjust for splits and bonuses, keeping raw prices for fills and band checks.
   - Build the NSE trading calendar from NIFTY 50 sessions and check it against NSE's holiday circular. *(qlib.md §10.2)*
6. **Turn the score into measured signals.**
   - Labels: forward return over N bars, plus an ATR triple-barrier.
   - Compute per-date IC and hit rate for each score component, with HAC t-statistics.
   - Drop components with no edge. *(ml4t.md improvement 3)*
7. **Purged walk-forward with a sealed holdout.** Log every trial; report deflated Sharpe, PSR and PBO before going live. *(ml4t.md improvements 4–5)*

**P2: models**
8. **Qlib baseline.**
   - Features: Alpha158 without VWAP, unless true VWAP is built from 1-minute bars.
   - Model: LightGBM.
   - Data: point-in-time NIFTY 200, daily.
   - Label: **next-session open→close** (`Ref($close,-1)/Ref($open,-1)-1`) to match MIS.
   - Evaluate with IC and Rank IC, plus our own cost-aware P&L. *(qlib.md §10.3–10.4, §10.8)*
9. **Cross-sectional ranking strategies on validated features.** Candidates:
   - 12-1 and 6-1 momentum
   - 52-week-high distance
   - low-volatility (NATR) rank
   - short-term reversal
   - beta-residual momentum
   - stock vs sector-index pairs

   Consider daily and swing alongside MIS. *(ml4t.md Part 2, strategies 1–8)*
10. **Integration.**
    - A nightly job writes `model_scores(score_date, symbol, score, rank_pct, model_id)`.
    - `AlgoSharpCore` reads the **previous** day's scores as a universe filter or score component.
    - Paper-trade first.
    - Retrain monthly on a rolling schedule; promote a new model only if its out-of-sample IC beats the incumbent's. *(qlib.md §10.6)*
11. **Regime gate.** Port FinRL's turbulence index (MIT, about 30 lines) together with live India VIX to block new entries on abnormal days. *(finrl.md)*

**P3: later**
12. Production safety:
    - an order state machine
    - set the position on fill, not on signal
    - startup reconciliation with the broker
    - stale-data rejection
    - drift monitoring (PSI, rolling IC)
    - a shadow-mode promotion gate *(ml4t.md improvements 9–10)*
13. Intraday Qlib (needs a patch for NSE session times), and RD-Agent for automated factor search, sandboxed and never on production credentials.
14. Optional RL allocator across validated strategy sleeves. It must beat equal-weight, inverse-volatility and minimum-variance after costs over at least 5 seeds.

## 5. India facts to keep at hand

Full details and sources are in [india-market.md](india-market.md).

- **Sessions:**
  - Pre-open 09:00–09:12; continuous trading 09:15–15:30.
  - **Closing auction 15:30–15:40 for F&O stocks since 7 Dec 2026.**
  - F&O trades until 15:45.
  - Auto square-off 15:25 at both Zerodha and Angel. AlgoSharp's 15:10 is safely earlier.
- **Tick sizes (since 15 Apr 2025):**
  - below ₹250: 0.01
  - ₹250–1,000: 0.05
  - ₹1,000–5,000: 0.10
  - ₹5,000–10,000: 0.50
  - ₹10,000–20,000: 1.00
  - above ₹20,000: 5.00
- **Lots and freeze limits:** NIFTY lot 65 and BANKNIFTY lot 30 (from Dec 2025/Jan 2026). Freeze limits change about monthly, so store them per date.
- **Expiries:** Tuesday since 1 Sep 2025; NIFTY is the only weekly expiry.
- **Data adjustment:** bhavcopy is unadjusted. Build your own split and bonus factors.
- **Regime breaks to flag in training data:**
  - STT hike, 1 Apr 2026
  - tick-size changes, Jun 2024 and Apr 2025
  - lot-size changes, Oct 2025 to Jan 2026
  - closing auction, 3 Aug 2026 and 7 Dec 2026
  - algo rules, 1 Apr 2026
