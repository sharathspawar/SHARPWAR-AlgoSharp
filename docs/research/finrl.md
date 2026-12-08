> Research report written 8 Dec 2026 from a read-only study of the upstream source. Nothing was installed or run. Paths under `/tmp/...` refer to the temporary clones used for the study; paths like `app/...` refer to `apex_terminal/` in this repo. **UNVERIFIED** marks claims not confirmed from source. See [README.md](README.md) for the synthesis and roadmap.

# FinRL / FinRL-X — research report (agent, 8 Dec 2026; static source reading, nothing run)

Repos: AI4Finance-Foundation/FinRL @d08e638 (MIT, ~17.3k★); AI4Finance-Foundation/FinRL-Trading "FinRL-X" @4409abe (Apache-2.0, ~4k★). Clones: scratchpad/research/finrl, research/finrl-trading.

## Architecture
- DataProcessor facade (finrl/meta/data_processor.py): alpaca, wrds, yahoofinance, fxmacrodata only. Others (ccxt, eodhd, joinquant, quantconnect, sinopac) import directly. No Indian ticker list (config_tickers.py).
- Use schema (a): long df `date` (str %Y-%m-%d), open/high/low/close (adjusted), volume, tic, day; sorted [date,tic]; data_split sets index = date.factorize() → every date must have every ticker. processor_yahoofinance hard-codes NYSE calendar + America/New_York → unusable for NSE.
- FeatureEngineer defaults (stockstats): macd, boll_ub, boll_lb, rsi_30, cci_30, dx_30, close_30_sma, close_60_sma. use_vix pulls US ^VIX (hard-coded). Turbulence (preprocessors.py:295-347): Mahalanobis distance of today's cross-sectional returns vs trailing 252-day mean/cov (pinv), causal; first 252 days = 0.
- Look-ahead hazards: global df.ffill().bfill() not grouped by ticker (preprocessors.py:180) — open issues #1496, #1463 (old #189).
- StockTradingEnv: state [cash, close×N, shares×N, indicators×N…]; action Box(-1,1,N)×hmax → integer shares; fills at same close observed; no slippage/volume/lot/short; cost pct 0.001; reward = Δ total asset × 1e-4 (absolute P&L, no risk term); turbulence ≥ threshold → liquidate all; member_col handles index survivorship.
- StockPortfolioEnv: softmax weights; reward = portfolio LEVEL (bug), transaction_cost_pct ignored. PortfolioOptimizationEnv: log-return reward, trf/wvm commission (default 0) — the correct one. FinRL-X uses the buggy StockPortfolioEnv.
- Agents: SB3 a2c/ddpg/td3/sac/ppo/tqc/crossq; ElegantRL; RLlib legacy API (likely broken on current Ray). Training budgets tiny (10k steps/algo/window). HFT and portfolio_allocation application folders are empty.

## Ensemble (ICAIF 2020), models.py:490-738
Expanding train → 63-day validation → pick argmax validation Sharpe among algos → trade next 63 days WITHOUT retraining on validation quarter (stale by a quarter). Adaptive turbulence threshold overwritten by fixed 99th pct (dead code). Static defects: KeyError 'tqc' in kwargs loop; ensemble_stock_trading.py passes 4 args to 6-arg function. Paper results (DJIA 2016–2020, recalled, UNVERIFIED): ensemble Sharpe 1.30 MaxDD −9.7% vs DJIA 0.47. Reproductions fail: issues #1070 (DJIA beat it), #1264 (not reproducible, maintainer concedes RL instability), #1359.

## Criticisms
Run-to-run instability; collapse to buy-and-hold (#1107; #1248 even with leaked future features); bad reward design; selection bias from argmax of noisy 63-day Sharpes; same-close fills; bfill leakage; code rot. FinRL-X's best result is rule-based Adaptive Rotation (Sharpe 1.10, MaxDD −21.5%) not DRL (0.93, −39%), self-reported.

## India: zero hits for NSE/Nifty/.NS etc. No calendar, VIX, cost model.

## AlgoSharp findings (read-only)
- backtest/engine.py: _calculate_metrics returns HARD-CODED mock metrics (win_rate 0.5, PF 1.5, DD 5, Sharpe 2.1); only VWAPCrossover wired; same-bar fills; no costs; short side never P&L'd; reads ohlcv_1m only.
- algosharp_core.py: rule-based intraday 3-layer; VIX/USDINR are manual constants in trading_config.py.

## Recommendation
Not now; never direct intraday RL. Order: (1) make backtester real (metrics, Indian costs, next-bar fills, short P&L); (2) lift turbulence index as regime gate (+ India VIX fetched) and the walk-forward validate→select protocol for rule-strategy parameters (retrain through validation); (3) optionally trial RL only as daily/weekly allocator across validated strategy sleeves vs equal-weight/inverse-vol/min-var after costs, ≥5 seeds, deflated Sharpe. Use PortfolioOptimizationEnv or own env with reward = log return − λ·turnover − κ·drawdown; decide at close t, fill open t+1. Compute: hours–2 days CPU. Licensing: MIT keep notice; Apache-2.0 needs license+NOTICE+change statement.
