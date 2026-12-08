# Experiment: event filter and trading less often (8 Dec 2026)

**Question:** can AlgoSharpCore become profitable by (a) skipping scheduled-event days, or (b) trading less often?
**Answer:** no. Both cut losses only by reducing the number of trades. No variant has a statistically significant positive edge, and none is profitable after charges.

## Setup
| Item | Value |
|---|---|
| Data | Yahoo 5-minute candles plus daily candles, AlgoSharp's 38-stock universe, **9 Sep – 8 Dec 2026 (60 sessions)** |
| Engine | `apex_terminal/scripts/backtest_files.py` (real backtester: next-bar fills, intrabar stops, NSE charges, 3 bp slippage per side) |
| Capital | ₹10k per stock, 5× MIS, so ₹3.8L in total |
| Strategy | AlgoSharpCore with the three bug fixes from PR #10 (stagnant exit, confidence cap, neutral depth) |
| Variants | All fixed **before** running, all reported below. "1st / 2nd half" splits at 24 Oct to check consistency. |

## Results
| Variant | Trades | Win % | Edge per trade before charges | Net P&L | Return | 1st half | 2nd half |
|---|---|---|---|---|---|---|---|
| A. Baseline (score ≥ 60) | 4,222 | 22.8 | −7.69 bp | −₹74,670 | −19.7% | −₹39,469 | −₹35,201 |
| Events: macro (RBI, CPI, IIP, GDP) | 3,610 | 22.7 | −7.68 bp | −₹63,875 | −16.8% | −₹34,332 | −₹29,543 |
| Events: company results | 4,087 | 22.4 | −7.85 bp | −₹72,883 | −19.2% | −₹38,627 | −₹34,257 |
| Events: both | 3,497 | 22.4 | −7.78 bp | −₹62,193 | −16.4% | −₹33,573 | −₹28,620 |
| B. Score ≥ 80 | 1,310 | 27.3 | −5.26 bp | −₹20,108 | −5.3% | −₹9,502 | −₹10,606 |
| C. Score ≥ 100 | 168 | 32.7 | **+2.50 bp** | −₹1,323 | −0.3% | −₹1,276 | −₹47 |
| D. Max 1 trade/stock/day | 1,388 | 25.4 | −7.79 bp | −₹24,665 | −6.5% | −₹13,814 | −₹10,851 |
| E. Target ≥ 0.75% away | 1,956 | 29.4 | −8.49 bp | −₹36,056 | −9.5% | −₹19,158 | −₹16,898 |
| F. B + D + E | 490 | 32.5 | −6.25 bp | −₹7,997 | −2.1% | −₹3,987 | −₹4,011 |

Charges are about **10.6 bp per trade**. Slippage is already inside "edge before charges".

## Is any edge real? (gross bp per trade, mean ± standard error)
| | n | Edge | t | Longs | Shorts |
|---|---|---|---|---|---|
| Score ≥ 60 | 4,222 | −7.59 ± 0.82 | **−9.2** | −7.13 bp (3,581) | −10.17 bp (641) |
| Score ≥ 80 | 1,310 | −5.09 ± 1.86 | −2.7 | −4.59 bp | −33.0 bp (23) |
| Score ≥ 100 | 168 | +2.51 ± 5.20 | 0.5 | +2.51 bp (all longs) | none |
| F | 490 | −6.22 ± 3.87 | −1.6 | −5.01 bp | −36.1 bp (19) |

## Conclusions
1. **The current strategy reliably loses** (t = −9.2). That is not bad luck.
2. **Event days are not the problem.** Event-day trades lose the same per trade as other days. The filter is kept as an option, off by default (`EVENT_FILTER`).
3. **The score carries some information at the top:** the edge rises from −7.7 bp (≥60) to −5.3 bp (≥80) to +2.5 bp (≥100). But even ≥100 is not significant and is far below the 10.6 bp cost.
4. **Shorts are the worst trades** at every threshold.
5. **Trading less mainly cuts losses by cutting trades.** Capping trades per stock (D) or requiring bigger targets (E) does not improve the per-trade edge.
6. **Limits:**
   - 60 days, one market regime.
   - The variant ranking was seen on this same data, so any "best" variant must be confirmed on new data: Angel's longer history and paper trading.

## Next
- **Confirm on longer history:** re-run A, B and C on Angel's history (months, not 60 days).
- **Paper-trade on new data:** run C (`score_threshold: 100`, longs only) in paper trading to collect data the setting was not chosen on.
- **Overhaul the score:** treat the strategy logic as the problem, not the trade frequency. The roadmap's "measure each score component's edge" step comes next.
