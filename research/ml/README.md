# AlgoSharp ML baseline

LightGBM on Qlib's Alpha158 features, trained on daily NSE candles. It follows the plan in
[`docs/research/README.md`](../../docs/research/README.md). Results are in [RESULTS.md](RESULTS.md).

**Research only. Nothing here places orders.** A model's scores may later feed `AlgoSharpCore` as a
filter, behind `RiskManager` and the kill switch (docs/research/qlib.md §10.6).

## Run
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # separate from apex_terminal
.venv/bin/python fetch.py            # Yahoo daily candles → data/ (git-ignored; personal use only)
.venv/bin/python test_features.py    # operator correctness + no look-ahead
.venv/bin/python train.py            # walk-forward train/eval → runs/<ts>/report.json, models/
```

## Files
| File | What it does |
|---|---|
| `universe.py` | About 110 large NSE stocks. This is *today's* list, so it carries survivorship bias (see the docstring). |
| `fetch.py` | Yahoo daily OHLCV, adjusted for splits, bonuses and dividends (Qlib-style factor). To be swapped for Angel One. |
| `features.py` | Alpha158 (157 features; VWAP0 dropped), re-implemented from Qlib's formulas (MIT) |
| `test_features.py` | Checks the vectorised operators against slow loops, and checks there is no look-ahead |
| `costs.py` | Indian MIS and CNC round-trip costs (₹82.68 / ₹237.82 on ₹1L), from docs/research/india-market.md |
| `train.py` | Labels, purged walk-forward, LightGBM (Qlib's benchmark parameters, untuned), IC, cost-aware portfolios, baselines, PSR and Deflated Sharpe, and the production model |

## Data and licensing
- **Yahoo Finance** data is used for personal, non-commercial research. It is not committed, and the model must not be sold or offered as a service.
- **NSE MCP data must not be used here.** NSE's terms forbid training models on it.
- Switch `fetch.py` to Angel One SmartAPI candles once that account is live, then retrain.
