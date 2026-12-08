# ML baseline results: 8 Dec 2026

**Verdict: the model finds a real, repeatable signal, but it does not make money after Indian costs. Don't trade it.**

This matches the research lessons (docs/research/README.md §1). The signal is useful as one input to AlgoSharp; it is not a strategy on its own.

## Setup
| Item | Value |
|---|---|
| Data | Yahoo daily, 106 NSE large caps (today's NIFTY-100-like list, so **survivorship-biased**), 2010-01-04 → 2026-12-08, 4,175 sessions. 52 rows with \|open→close\| > 20% excluded as suspect. |
| Features | Alpha158: 157 features (VWAP0 dropped), verified against reference loops; no look-ahead |
| Model | LightGBM with Qlib's published Alpha158 parameters. **Not tuned** on our data. Early stopping on the last 12 months of each training span. |
| Labels | **MIS:** next session open→close. **SWING:** next open → close 5 sessions later. Trained on the per-day cross-sectional rank. |
| Validation | Expanding walk-forward, one model per test year 2016–2025, with a (horizon + 1)-session purge. **2026 is a sealed holdout, looked at once.** |
| Portfolios | Top-10 long, and top-10 / bottom-10 long-short, equal weight. MIS rebalanced daily, SWING every 5 sessions without overlap. |
| Costs | Zerodha charges at ₹1L per position (MIS ₹82.68, CNC ₹237.82 per round trip) **plus 3 bp slippage per side (an assumption)**. That gives MIS **14.27 bp** and SWING **29.78 bp** per round trip. |

## Results

### MIS (next-day intraday)
| | Walk-forward 2016–2025 | Holdout 2026 |
|---|---|---|
| IC / Rank IC | **0.050 / 0.061** (t = 17.0 / 22.0) | 0.033 / 0.040 (t = 3.5 / 4.3) |
| Top-10 long, gross | +3.68 bp/day, Sharpe 0.61 | −1.62 bp/day |
| Top-10 long, **net** | **−10.6 bp/day, Sharpe −1.75** | −15.9 bp/day, Sharpe −3.12 |
| Long-short, gross | +28.2 bp/day, Sharpe 4.27 | +12.4 bp/day, Sharpe 2.36 |
| Long-short, **net** (2 legs of costs) | **−0.3 bp/day, Sharpe −0.05** | −16.2 bp/day, Sharpe −3.08 |
| Top-10 minus universe (gross) | +12.2 bp/day, Sharpe 3.51 | +2.0 bp/day, Sharpe 0.68 |
| Break-even cost (long) | 3.7 bp per round trip vs 14.3 bp actual | — |
| Baselines (IC) | reverse today's move 0.011; 20-day momentum −0.005 | 0.029 / −0.006 |

### SWING (5-day hold)
| | Walk-forward 2016–2025 | Holdout 2026 |
|---|---|---|
| IC / Rank IC (non-overlapping) | **0.031 / 0.039** (t = 5.1 / 6.9) | 0.012 / 0.022 (t = 0.7 / 1.4, not significant) |
| Top-10 long, gross | +41.7 bp / 5 days, 20.8%/yr, Sharpe 1.06 | +6.1 bp |
| Top-10 long, **net** | **+11.9 bp / 5 days, 4.1%/yr, Sharpe 0.30, max DD −50%** | −23.7 bp, −12.6%/yr |
| Universe equal-weight, net | −0.1 bp, Sharpe 0.0 | −30.4 bp |
| Top-10 minus universe (gross) | +12.1 bp, Sharpe 0.67 | +6.8 bp, Sharpe 0.41 |

### Overfitting checks
- Probabilistic Sharpe ratio (is the net Sharpe > 0?):
  - MIS long: 0.00
  - MIS long-short: 0.44
  - **SWING long: 0.83**
- Deflated Sharpe, accounting for the 8 portfolio trials: **every one is below 0.01**. Nothing is significant after allowing for the trials we ran.

## What it tells us
1. **The signal is real.** The model ranks next-day intraday returns with IC 0.050, comparable to Qlib's own LightGBM benchmark on China's CSI300 (≈0.045). It held in the untouched 2026 holdout (t = 3.5). Both no-ML baselines have IC near zero.
2. **Costs eat all of it.** The long side earns 3.7 bp a day before costs, against 14.3 bp of costs. Long-short earns 28 bp gross and pays 28.5 bp. This is exactly ML4T's warning: intraday ML edges don't survive a few bp per leg.
3. **There is a structural headwind on buying intraday.** Across every year from 2010 to 2026, these stocks gain overnight (+4 to +26 bp a day on average) and lose during market hours (−2 to −18 bp; only 2014 was positive). This is the documented overnight-return effect, not a data glitch: the open equals the previous close on only 0.47% of days. An MIS long strategy starts about 10 bp/day behind, so **AlgoSharp's long-biased intraday design is fighting the market's own pattern.**
4. **Holding for 5 days is the only version that is positive after costs** (+4.1%/yr, Sharpe 0.30), but it fails the deflated Sharpe test and weakened in 2026 (IC t = 0.7). It is not evidence of an edge.
5. **Most useful features** (by gain), all OHLCV:
   - QTLD5 (5-day 20th-percentile close)
   - KLEN (today's range)
   - HIGH0
   - CORR10 / CORR60 (price-volume correlation)
   - STD30 / STD60
   - MA5
   - RSQR60
   - VSTD60

## What would move it forward
- **Use the score as a filter, not a strategy:** e.g. only allow AlgoSharp's existing setups in the model's top third, or avoid its bottom third. Then measure that in the real backtester (roadmap P0).
- **Fewer trades with bigger expected moves:** trade only when the model is extreme and the expected move clears costs; weekly rebalancing; holding through the overnight effect (CNC, swing).
- **Fix the known biases:**
  - Use a point-in-time universe instead of today's list.
  - Use Angel data instead of Yahoo.
  - Measure real slippage instead of assuming 3 bp.
- **Re-test the short side of MIS.** In 2016–2025 the bottom-10 lost 24.5 bp/day intraday, so shorting them would have netted about +10 bp/day. The 2026 holdout shows roughly 0 net, and we went looking for this *after* seeing the results. Treat it as a hypothesis for fresh data only.

## Production model (research use only)
- Trained 8 Dec on all data to 4 Dec, saved as `models/lgb_alpha158_mis.txt` (git-ignored).
- Its top 10 for the next session: ICICIGI, APOLLOHOSP, SBILIFE, COALINDIA, PETRONET, ONGC, MARICO, INDHOTEL, NAUKRI, ICICIBANK.
- Given the results above, **these are not trade recommendations.**

Full metrics are in `RESULTS.json`. The run took 80 seconds.
