# Momentum strategy vs real index funds (8 Dec 2026)

**Question:** is running our own monthly momentum strategy better than buying an index fund?
**Code:** `research/ml/compare_funds.py` (fund NAVs from api.mfapi.in, which mirrors AMFI data; direct growth plans).

## ₹5,00,000 lump sum, 12 Mar 2021 → 7 Dec 2026 (since the oldest Nifty200 Momentum 30 fund)
| | Kind | CAGR | Sharpe | Max DD | Value pre-tax | Value after tax |
|---|---|---|---|---|---|---|
| Momentum 12-1 + market filter, 106 stocks | backtest | 23.1% | 1.01 | −31.7% | ₹16.5L | ₹13.7L (tax paid yearly) |
| Same, 93 stocks listed by 2010 | backtest | 21.0% | 0.94 | −24.9% | ₹14.9L | ₹12.5L |
| Nifty Midcap 150 index fund (Motilal Oswal) | **real** | 17.8% | **1.08** | −21.2% | ₹12.8L | ₹12.0L |
| Nifty Next 50 index fund (ICICI Pru) | real | 14.4% | 0.87 | −26.7% | ₹10.8L | ₹10.2L |
| Nifty200 Momentum 30 index fund (UTI) | real | 14.2% | 0.80 | −31.5% | ₹10.7L | ₹10.1L |
| Nifty 50 index fund (Nippon) | real | 11.0% | 0.84 | −16.6% | ₹9.1L | ₹8.8L |

## Since Jan 2013 (Nifty 50 and Next 50 funds only)
| | CAGR | Max DD | Value after tax |
|---|---|---|---|
| Strategy, 93 stocks, after yearly tax (backtest) | 20.9% | −29.8% | ₹70.4L |
| Nifty Next 50 index fund | 14.0% | −41.1% | ₹28.0L |
| Nifty 50 index fund | 12.0% | −38.2% | ₹21.9L |

## Reading it honestly
- **The backtest is not comparable one-to-one.** The strategy is a backtest on today's large caps, so survivorship bias flatters it, and momentum most of all. The funds are real money after expenses and tracking error.
- **The closest real equivalent did far worse.** The Nifty200 Momentum 30 fund, a real momentum strategy, made **14.2%** against our backtest's 21–23% over the same years. Part of that gap is differences in rules (30 stocks, semi-annual rebalancing, no market filter). Much of it is likely backtest optimism.
- **A plain Midcap 150 fund matched the less-biased strategy after tax:** ₹12.0L vs ₹12.5L. It did so with **a better Sharpe ratio and a smaller drawdown**, no trading, no static IP, and tax deferred until sale.
- **Tax matters.** Monthly rotation realises short-term gains every year (20%). A fund held more than a year pays 12.5% on gains above ₹1.25L, once.
- **One regime.** 2021–2026 was a strong period for mid caps; that may not repeat.

## Conclusion
On the evidence so far, **a low-cost index fund is at least as good as running this strategy**, and much simpler. The strategy has to prove otherwise in forward (paper) results, net of tax, before real money goes into it.

*Research, not investment advice. The author is not a SEBI-registered adviser.*
