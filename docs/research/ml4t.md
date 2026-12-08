> Research report written 8 Dec 2026 from a read-only study of the upstream source. Nothing was installed or run. Paths under `/tmp/...` refer to the temporary clones used for the study; paths like `app/...` refer to `apex_terminal/` in this repo. **UNVERIFIED** marks claims not confirmed from source. See [README.md](README.md) for the synthesis and roadmap.

# ML4T (Stefan Jansen, MIT): what AlgoSharp can learn

**Scope and sources**
- The repo was cloned read-only, shallow, into `/tmp/claude-1000/s/571377139701/scratchpad/research/`:
  - `ml4t/`: `main`, the **3rd edition** (3e). 27 chapters plus 9 case studies, head 9f1f645, 2026-12-04.
  - `ml4t_2e/`: branch `second-edition`, the **2nd edition** (2e). 24 chapters. This is where the items named in the brief live: MultipleTimeSeriesCV, Zipline, the 101 Alphas and wavelets.
- Notebooks were extracted to text in `research/txt2e/` and `research/txt3e/`. Nothing was installed or run, and nothing was written to the AlgoSharp repo.
- Five parallel readers covered the chapters. I checked the key claims myself: the MultipleTimeSeriesCV source, the 3e `cv_splits` purge logic, and all the AlgoSharp code.
- Numbers come from notebook outputs, configs or the author's markdown. Anything not seen there is marked UNVERIFIED. Results that exist only as HTML or figures (most 2e pyfolio tear-sheets) are UNVERIFIED.

**Bottom line**
- Across both editions, three things kill strategies: costs, turnover and selection bias. Model choice matters much less.
- Simple baselines usually match or beat sophisticated ones: equal weight, Ridge, NLinear, shallow GBM with MAE loss, and no stop/target overlay.
- Intraday ML signals (2e ch12 on 1-minute bars; 3e NASDAQ-100 on 15-minute bars) show real IC but don't survive costs of a few bp per leg.
- AlgoSharp has no validation layer:
  - Its backtester returns **hard-coded metrics**.
  - It only replays the VWAP toy strategy.
  - There is **no cost model anywhere** in the app.
  - The score weights and threshold are untested hand rules.

---

## Part 1a. 2nd edition, chapter by chapter (`ml4t_2e/`)

| Ch | Topic | Features / factors (exact) | Models and validation | Backtest and costs | Results seen | Pitfalls (author's, or bugs found) |
|---|---|---|---|---|---|---|
| 01 | Industry overview (README only) | – | – | – | – | Point-in-time data; multiple testing; CV must be adapted for time series |
| 02 | Market and fundamental data: `01_NASDAQ_TotalView-ITCH_Order_Book/*`, `02_algoseek_intraday`, `04_sec_edgar` | Tick bars; 1-minute bars (OHLC, VWAP, trade count); volume bars (`cumvol / (shares/(60*7.5))`); XBRL TTM P/E | – | – | – | EPS indexed by period end rather than filing date, about 1 month of look-ahead |
| 03 | Alternative data (scrapers) | – | – | – | – | Criteria for judging alt data |
| 04 | Alpha factor research: `01_feature_engineering`, `02_how_to_use_talib`, `03_kalman_filter_and_wavelets`, `04_single_factor_zipline`, `06_performance_eval_alphalens` | See the three groups below the table | Alphalens: `periods=(5,10,21,42)`, 5 quantiles | Zipline weekly; long bottom 25 / short top 25 of the MeanReversion factor among the top 1,000 by 30-day average dollar volume; `PerShare(0.01)` plus default `VolumeShareSlippage` | IC 5D 0.022 (t 4.26), 10D 0.026 (t 5.53), 21D 0.017, 42D 0.003 (n.s.); top–bottom spread 28.6 bp at 5D | Full-sample winsorisation and beta-mean imputation (look-ahead); survivorship in Quandl WIKI |
| 05 | Strategy evaluation: `01_backtest_with_trades`, `02_backtest_with_pf_optimization`, `03_pyfolio_demo`, `04_mean_variance_optimization`, `05_kelly_rule` | Same MeanReversion factor, 50/50 names, weekly | PyPortfolioOpt max-Sharpe; SLSQP frontier; Kelly | `PerShare(0.00075, min 0.01)` with `VolumeShareSlippage(volume_limit=0.0025, price_impact=0.01)` | pyfolio: annual return 1.96%, Sharpe 0.433, max drawdown −5.84%, beta 0.12. Kelly f* = 1.197 (μ .058, σ .216) | Everything is in-sample; "risk parity" coded as weights ∝ σ (bug); rf-rate unit bug |
| 06 | ML process: `02_mutual_information`, `04_cross_validation.py` | MI of ch04 features vs sign of the target | KFold, TimeSeriesSplit demos | – | Summed MI rises from 0.033 (1m) to 0.20 (12m), inflated by overlapping labels | README explains purging and embargo (López de Prado); not implemented in this chapter |
| 07 | Linear models: `02_fama_macbeth`, `03_preparing_the_model_data`, `05_predicting_stock_returns_with_linear_regression`, `06_evaluating_signals_using_alphalens`, `08_..._logistic_regression` | Daily features: TA-Lib RSI(14); BB(20) as `log1p((up−c)/up)` and `log1p((c−low)/c)`; ATR(14) and MACD z-scored per ticker over the full sample (look-ahead); returns over 1/5/10/21/42/63 days, clipped and geometric-averaged; lags 1–5; targets `return_{h}d.shift(-h)` | MultipleTimeSeriesCV(75 splits, train 63, test 10, lookahead 1). Ridge alphas `logspace(-4,4,9)` ×(1,5); Lasso alphas `logspace(-10,-3,8)`; logistic C `logspace(-5,5,11)` | Alphalens with next-open prices | Daily IC about 1.5–2%; ridge best 1.93% (α 100); lasso 1.94% (α 1e-5); Alphalens 1D IC 0.020 (t ≈ 3); logistic AUC 0.525; Fama-MacBeth market premium t 2.995 | Hyperparameter picked on the reported folds (selection bias); "top 10 coefficients" code actually shows the smallest |
| 08 | ML4T workflow: `01_multiple_testing/deflated_sharpe_ratio.py`, `02_vectorized_backtest`, `03_backtesting_with_backtrader`, `04_ml4t_workflow_with_zipline/*` | Zipline in-pipeline model: ranked Returns(63/215), Vol 3M, 1-month mean reversion, MACDSignal, TrueRange, 5-day money flow, 252-day trendline slope, price oscillator | `SGDRegressor(L2)` retrained Monday/Wednesday/Friday on a 504-day window | **Zero costs**: `FixedSlippage(0)` and `PerShare(0)`; the backtrader commission line is commented out | backtrader +0.78% over about 3 years | DSR code implements only E[max SR] (the False Strategy Theorem), not full DSR. The vectorized backtest enters at the open of t using the close of t (look-ahead), and its long/short selection is inverted (bug) |
| 09 | Time series: `05_cointegration_tests`, `06_statistical_arbitrage_with_cointegrated_pairs`, `07_pairs_trading_backtest` | See "Ch09 pairs trading" below the table | Johansen: trace0 > 15.4943 and trace1 > 3.8415. Engle-Granger: minimum p < .05 over both directions. The notebook trades the **OR** of the two, although notebook 05 recommends the AND | backtrader, $1M, daily re-sizing to `1/(n pairs)`, pair stop at spread return −20%, **no costs** | Portfolio value 1.0M → 1.103M (2018-02); final figures UNVERIFIED. Johansen significant on 3.2% of more than 46k pairs, EG on 6.5%, 366 pairs agree | Universe chosen with look-ahead; multiple testing across thousands of pairs |
| 10 | Bayesian ML: `03_bayesian_sharpe_ratio`, `04_rolling_regression`, `05_stochastic_volatility` | Student-t returns; Sharpe = μ/σ·√252 as a posterior; GaussianRandomWalk α/β for a time-varying hedge ratio | PyMC3 NUTS | – | Figures only (UNVERIFIED) | Sharpe as a distribution, not a point estimate |
| 11 | Random forest, Japan: `04_japanese_equity_features`, `05_random_forest_return_signals`, `07_backtesting_with_zipline` | Returns over 1/5/10/21/63 days plus cross-sectional 20-quantiles; PPO, NATR, RSI; `bbl = c/lower`, `bbu = upper/c`; weekday/month | LightGBM `boosting='rf'`, grid of 18 configurations; MultipleTimeSeriesCV with train {5y, 3y, 1y, 126, 63}, test {5, 21}, lookahead = horizon | Zipline Stooq, 25/25 names, `PerShare(0.05, min 1)` | Best daily IC 0.0135 (1d) to 0.0326 (21d) | The Alphalens IC of 0.66 is invalid: `y_test` was averaged into the factor (bug) |
| 12 | GBM: `04`–`09` daily US, `10_intraday_features`, `11_intraday_model` | See "Ch12 GBM pipelines" below the table | See below | Daily: Zipline `PerShare(0.001)`, zero slippage. Intraday: vectorized | See below | Daily: universe and z-scores use the full sample. Intraday: the author says profits "disappear as soon as we allow for minuscule trading costs" |
| 13 | Unsupervised: `03_pca_and_risk_factor_models`, `04_pca_and_eigen_portfolios`, `04_hierarchical_risk_parity/*` | PCA on winsorised returns (first PC ≈ 30% of variance; 10 PCs ≈ 60%); eigenportfolios (top 4 PCs normalised to sum to 1); HRP with distance √((1−ρ)/2), single linkage, quasi-diagonalisation, bisection α = 1 − v0/(v0+v1) | – | Zipline: equal weight vs max-Sharpe vs HRP on ch12 signals, `PerShare(0.001, min 1)` | UNVERIFIED | All in-sample |
| 14–16 | NLP: bag-of-words, LDA, word2vec, doc2vec | Text features | Naive Bayes, logistic regression, LightGBM | – | Accuracies only | No P&L |
| 17 | Feed-forward nets | ch12 features | Dense nets {(16,8)…(64,32)}, tanh, dropout; MultipleTimeSeriesCV (12 splits, train 4 years, test 63) | Zipline, no commission | Alphalens IC 0.020 (1D) to 0.058 (21D) | Best epoch chosen on the test folds |
| 18 | CNN-TA: `05_engineer_cnn_features`, `06_create_cnn_ta_images`, `07_cnn_for_trading` | 15 TA-Lib indicators × periods 6..20: RSI, WILLR, BBH, BBL, NATR, PPO, MACD, MOM, WMA, EMA, CCI, CMO, ROC, ADOSC, ADX; plus FF5 betas. MI keeps the top 15 and the images are Ward-ordered 15×15 | Conv2D(16) → Conv2D(32) → Dense(32); MultipleTimeSeriesCV (16 splits, train 5×252, test 105) | Zipline, zero cost | IC 0.008 (1D) to 0.015 (10D) | Weak signal; epoch chosen on the test folds |
| 19 | RNNs | LSTM on index levels; weekly-return sequences with ticker embedding; GRU on SEC filings | – | – | Price-level LSTM "IC 0.98" is meaningless; weekly sign LSTM AUC 0.637; filing GRU IC 7.65% | Predicting levels inflates fit |
| 20 | Conditional autoencoder | 15 Green-Hand-Zhang characteristics: mom1m, mom12m, chmom, indmom, maxret, mom36m, turn, turn_std, mvel, dolvol, ill, retvol, beta, betasq, idiovol | Gu-Kelly-Xiu CAE, grid of units × factors; MultipleTimeSeriesCV weekly | Alphalens | CV IC 0.027, but Alphalens IC is negative (sign inverted) | Look-ahead in `turn` |
| 21 | TimeGAN | seq 24, hidden 24 | – | – | Discriminator AUC 0.28 | – |
| 22 | Deep RL: `04_q_learning_for_trading`, `trading_env.py` | State: returns 1/2/5/10/21, STOCHRSI, MACD signal, ATR, STOCH d−k, ULTOSC, scaled over the full history (look-ahead) | DDQN (256, 256) | Env cost 10 bp per unit traded plus 1 bp per idle day | Agent 46.8% vs market 17.6% (in-sample, no holdout) | – |
| 23 | Next steps | – | – | – | – | "Backtest overfitting is a huge challenge" |
| 24 | Alpha library: `02_common_alpha_factors`, `03_101_formulaic_alphas`, `04_factor_evaluation`, `05_alphalens_analysis` | See "Ch24 alpha library" below the table | LightGBM on 134 features | Alphalens | Validation IC 0.019 with early stopping on the test fold (optimistic); alpha054 IC 0.002 | alpha001 bug (`*-.5` instead of `-0.5`, and it mutates the shared close frame) |

**Ch04 features (2e)**
- **Monthly returns:** `return_{L}m = clip(pct_change(L), q01, q99) → (1+r)^(1/L) − 1` for L in 1/2/3/6/9/12.
- **Momentum:** `momentum_L = return_Lm − return_1m`, and `momentum_3_12 = return_12m − return_3m`.
- **Fama-French 5 betas:** RollingOLS over 24 months, then lagged.
- **Other inputs:**
  - TA-Lib parameters: BBANDS(21, 2, 2), RSI(14), MACD(12, 26, 9).
  - Kalman filter: pykalman with transition covariance .01.
  - Wavelets: db6 with soft threshold. These are non-causal and for illustration only.
  - MeanReversion factor: `(last 21-day return − mean)/std` over 252 days.

**Ch09 pairs trading (2e)**
- **Hedge ratio:** Kalman regression with δ = 1e-3, on Kalman-smoothed prices.
- **Half-life:** `−ln2/β` from an OLS of Δspread on lagged spread.
- **Z-score window:** 2 × half-life.
- **Trading rules:** enter when |z| crosses 2 (only in the first 3 months of each period); exit on a zero crossing.

**Ch12 GBM pipelines (2e)**
- **Daily US, features:**
  - TA-Lib: RSI(14), BB(20) transforms, NATR, z-scored ATR(14), PPO, z-scored MACD.
  - Returns over 1/5/10/21/42/63 days, plus cross-sectional deciles and sector quintiles.
- **Daily US, model:** LightGBM grid of learning rate {.01, .1, .3} × leaves {4, 8, 32, 128} × feature fraction {.3, .6, .95} × min_data {250, 500, 1000}, with an IC eval metric. CatBoost was also run. CV is MultipleTimeSeriesCV with train {1134, 252}, test 63, lookahead {1, 5, 21}.
- **Daily US, results:** best daily IC 0.0247 (1d), 0.0428 (5d), 0.0954 (21d). Alphalens 1D IC 0.020, spread 12.2 bp.
- **Intraday (NASDAQ-100 1-minute bars), features:**
  - Minute of day; `ret{1..10}min`; repeat-up/down tick volume share.
  - TA-Lib: BOP, CCI(14), MFI(14), STOCHRSI(14, 14, 3), STOCH(14, 3, 3), NATR.
  - `trades_bid_ask = (ask vol − bid vol)/vol`; stock_id.
  - Label: next bar's return.
- **Intraday, model:** LightGBM with 16 leaves, min_data_in_leaf 500, 250 rounds. CV is MultipleTimeSeriesCV with `date_idx='date_time'`, train 1 year of minutes, test 1 month, 23 folds.
- **Intraday, results:** out-of-sample IC 2.96% pooled and 3.21% per-minute mean. Decile 10 averages +0.0037% per minute and decile 1 −0.0040%, at zero cost. The edge disappears at 0.2–0.3 bp of cost.

**Ch24 alpha library (2e)**
- **Stored TA-Lib factors:**
  - BB_UP, BB_LOW, BB_SQUEEZE (20); HT_TRENDLINE/c − 1; SAR(.02, .2)/c − 1.
  - ADX, ADXR (14); PPO; AROONOSC; BOP; CCI; MACD 12/26/9 (line, signal, histogram); MFI; RSI; STOCHRSI; STOCH ratio; ULTOSC(7, 14, 28); WILLR.
  - AD, ADOSC(3, 10), OBV (each volume-normalised); ATR/close.
  - Rolling FF5 betas plus intercept over 21, 63 and 252 days.
- **WorldQuant 101 alphas:**
  - **82 implemented:** 1–47, 49–55, 57, 60–62, 64–66, 68, 71–75, 77, 78, 81, 83–86, 88, 92, 94–96, 98, 99, 101.
  - **19 stubbed:** 48, 56, 58, 59, 63, 67, 69, 70, 76, 79, 80, 82, 87, 89, 90, 91, 93, 97, 100. These need IndNeutralize or market cap.
  - **Approximations:** `vwap ≈ (O+H+L+C)/4`, `adv20` = mean share volume, `log` implemented as `log1p`.
  - **Example formulas:**
    - #12 `sign(Δvol) · (−Δclose)`
    - #101 `(c − o)/((h − l) + .001)`
    - #54 `−(l − c)·o⁵ / ((l − h)·c⁵)`
    - #33 `rank(−(1 − o/c))`
    - #41 `√(h·l) − vwap`
    - #6 `−corr(open, volume, 10)`
  - All of them can be computed from OHLCV.

### MultipleTimeSeriesCV (2e `utils.py`): exact behaviour (I checked the source)

**Signature:** `MultipleTimeSeriesCV(n_splits=3, train_period_length=126, test_period_length=21, lookahead=None, date_idx='date', shuffle=False)`. The data is a symbol/date MultiIndex panel.

**How the splits are built**
1. `days` = the unique dates, sorted **descending** (`days[0]` is the latest).
2. For fold i:
   - `test_end = i·T`
   - `test_start = test_end + T`
   - `train_end = test_start + lookahead − 1`
   - `train_start = train_end + train_len + lookahead − 1`
3. Rows are selected with `date > days[start]` and `date <= days[end]`, so:
   - The test set has exactly T dates; fold 0 ends on the last date.
   - The training set has `train_len + lookahead − 1` dates (a quirk).
4. It yields positional row indices from `reset_index()`.

**What it does well**
- **Purging is exact for a fixed horizon h:** h−1 dates are dropped between train and test. The last training label (return t → t+h) ends exactly on the first test date.
- Because it is walk-forward only (training always precedes test), **no embargo is needed**.

**Limitations**
- One path only; no CPCV.
- The purge is a fixed h counted in panel dates. It cannot handle variable-horizon (for example triple-barrier) labels, and it can leak if a ticker has missing days.
- `shuffle` is a no-op bug: it shuffles a temporary list.
- There is no bounds check.
- Hyperparameters are typically chosen on the same folds that are then reported.

---

## Part 1b. 3rd edition, chapter by chapter (`ml4t/`)

| Ch | Topic and notebooks | Methods, features and parameters | Results seen | Lessons and pitfalls |
|---|---|---|---|---|
| 01 | Process is edge: `factor_regimes`, `macro_regimes` | GMM regimes (full covariance, n_init 10) on 25 FRED series and on AQR factors | 4 macro clusters, silhouette 0.327 | Regimes are a risk lens, not a timing signal |
| 02 | Data universe: `02_corporate_actions`, `14_point_in_time_validation`, `15_survivorship_bias_detection` | Backward adjustment factors: split `f_{t−1} = f_t / R`; dividend `m = 1 − D/P_{t−1}`. Leak test: correlation of the feature's own return with the next return (`LEAK_THRESHOLD` 0.30). Lag by rows, not calendar days | A centred MA leaks (0.389 vs trailing −0.079). Repairing returns flipped survivorship bias from −13.6 pp to +8.3 pp | PIT and survivorship are invariants; distrust daily returns above 100% and returns off zero-volume sessions |
| 03 | Microstructure: `14_itch_bar_sampling`, `15_itch_lee_ready`, `16_itch_information_bars`, `17_databento_bar_sampling`, `18_algoseek_jump_detection` | Tick, volume, dollar, tick-imbalance (`|Σb| ≥ τ`, fixed τ) and run bars. Lee-Ready: quote test, then tick test. Jumps: RV = Σr², BV = μ₁⁻²Σ|r_i||r_{i−1}|; Lee-Mykland L = r/σ̂ (K = 12, α = .01, critical value 5.095) | Volume bars' JB statistic 2.44 vs time bars' 190.8; Lee-Ready 94.5% accurate; K = 12 over-flags jumps (19% vs 1%) | Activity-time bars normalise returns |
| 04 | Fundamental and alternative data | PIT pipelines: XBRL, Form 4, 13F, FRED (re-dated to publication), COT, prediction markets | XBRL Frames lag a median 401 days | Join on announcement date |
| 05 | Synthetic data | GBM, Heston, GARCH, bootstrap; TimeGAN, Tail-GAN, Sig-CWGAN, Diffusion-TS | – | Used for validation stress |
| 06 | Strategy definition: `01_where_ideas_come_from`, `02_cv_foundations` | Edge taxonomy SLOW / WRONG / RISK. 12-1 momentum on ETFs. Walk-forward, nested walk-forward, CPCV (6 groups, 2 test groups, 15 splits, 5 paths, embargo 2). Purge rule `TrainEnd ≤ ValStart − h` counted in **sessions** | Q5−Q1 = 26 bp/month, t 0.91; a 21-calendar-day purge removes only 14 sessions | Five leakage channels: label, standardisation, threshold, survivorship, PIT |
| 07 | Learning task: `02_preprocessing_pipeline`, `03_label_methods`, `04_maximum_favorable_adverse_excursion`, `05_signal_evaluation`, `06_ic_inference`, `07_multiple_testing`, `08_causal_sanity_checks` | See "Ch07 details" below the table | See below | See below |
| 08 | Financial features: `01_price_volume_features`, `02_microstructure_features`, `03_structural_cross_instrument_features`, `04_fundamentals_macro_calendar`, `05_feature_selection` | See the feature catalogue (Part 3). Selection pipeline: drop |r| > .9 (57 → 45), cluster to 10 representatives, BH on HAC p-values, IC floor .01, bootstrap sign stability ≥ 80% | Only 1 of 53 ETF features survives BH (dist_52w_low, IC .073, NW t 4.72); final set of 8 | Kyle λ is only the ratio form; VPIN is absent; OFI must be lagged (same-bar correlation .52 vs next-bar .21) |
| 09 | Model-based features: `02_structural_breaks` … `14_panel_features` | See "Ch09 details" below the table | See below | Fit on train, use filtered outputs (never smoothed), refit per fold. Regime as a feature is roughly useless; mixture-of-experts is worse |
| 10 | Text: `01_word2vec_training` … `09_filing_text_signals` | word2vec, asset embeddings, FinBERT, DeBERTa, ModernBERT; news "surprise" = cosine distance from the prior 20-day mean embedding | All news ICs ≈ 0 (t 0.15); filing `narrative_change` IC −0.12 at 5D | Pretraining contamination; duplicates; use filing date |
| 11 | Linear pipeline: `02_regularization_paths`, `04_nested_cv_hpo`, `06_conformal_prediction`, `08_ml_backtest_intro` | Ridge, Lasso, ElasticNet; nested walk-forward (purge 21, embargo 10); Optuna TPE with 20 trials; split conformal, CQR, ACI | Ridge IC .048 vs OLS .023. Non-nested IC .0251 vs nested .0051 (+391% inflation). Ridge top-10 ETFs at 10 bp: Sharpe 0.39 net vs equal weight 0.60 | IC and net Sharpe rank strategies differently; turnover is the wedge |
| 12 | GBM: `04_optuna_tuning`, `05_cross_library_hpo`, `07_hpo_comparison`, `11_conformal_gbm`, `12_case_study_insights` | LightGBM, XGBoost, CatBoost; leaves {7, 15, 31, 63}; loss MSE/MAE/Huber; Optuna with MedianPruner; embargo h+1 | GBM beats linear in all 9 case studies; MAE best in 5. More trials: validation IC up from .060 to .156 while test IC fell from .064 to −.011 | Tuning overfits the validation window; tuned settings don't transfer across assets |
| 13 | DL time series: `01`–`12` | MLP, CNN, LSTM, GRU, N-BEATS, PatchTST, iTransformer, TCN, TSMixer, Mamba, Chronos, TTM | NLinear best deep model in 6 of 8; transformers ignore input order; foundation models IC < 0 zero-shot | Beat zero, persistence and Ridge first |
| 14 | Latent factors: PCA, eigenportfolios, IPCA, RP-PCA (κ = 10), CAE, GAN SDF, supervised autoencoder | – | ETF CAE IC .089 [.039, .139]; SDF Sharpe train 1.28 → test −0.01 | Variance explained is not pricing ability |
| 15 | Causal: DoWhy, EconML DML (walk-forward cross-fitting), BSTS, PCMCI | Driscoll-Kraay standard errors | All 9 DML intervals include 0; i.i.d. standard errors 2.4–13× too narrow | Causal checks are about identification, not alpha |
| 16 | Simulation: `01`–`18` | See "Ch16 details" below the table | See below | See below |
| 17 | Portfolio construction: MVO, Ledoit-Wolf / risk parity, Kelly, HRP, conformal sizing, deep-learning allocators | Kelly f* = μ/σ², Σ⁻¹μ; conformal sizing weight ∝ 1/interval width | Full Kelly ruin; half Kelly trough 12.7%. Allocator holdout Sharpe standard error ≈ 0.71 (differences not separable). Replay at 10+5 bp: +13.6% → −0.6% | Fractional Kelly is "a cap, not a fix"; equal weight is hard to beat |
| 18 | Transaction costs: `01_cost_taxonomy` … `12_commission_slippage_comparison` | See "Ch18 details" below the table | See below | See below |
| 19 | Risk: `01_var_cvar`, `02_exit_strategies`, `03_position_sizing_mae_mfe`, `06_stress_testing`, `07_drift_detection`, `11_systematic_risk_sweep` | VaR: historical, Gaussian, Cornish-Fisher, t-MC, EWMA .94, with Kupiec test. Exits on 100 random SPY entries. MAE-based stops. PSI and domain-classifier drift | Stop / trail / ATR exit differences all within one standard error. **Every stop/target configuration underperformed no rules out of sample** (−0.78 to −1.09 vs −0.23). MAE stop of 3.58% catches 62.5% of losers vs 14.3% of winners | "Separation is not profit." Retrain only if performance degrades **and** drift alerts fire |
| 20 | Synthesis: `01_aggregate_synthesis` … `08_recommendations` | Gates: positive IC → validation → costs → holdout | 9/9 → 8/9 → 8/9 → 5/9 pass. Median signal Sharpe: monthly 0.80, daily 0.17, 8-hour −1.16, **15-minute −6.29**. Overlays: median ΔSharpe −0.33 to −0.43 | "The default is no overlay"; only daily and monthly strategies passed |
| 21 | RL execution and hedging | PPO vs TWAP vs Almgren-Chriss | Implementation shortfall: PPO 44 bp, A-C 52 bp, TWAP 53 bp (std about 200 bp); reward hacking | TWAP or A-C slicing is enough |
| 22–24 | RAG, knowledge graphs, agents | Hybrid BM25+dense retrieval; graph RAG; read-only agents | GNN features: no IC gain; agent "skill" was contamination | Never give an LLM an order tool |
| 25 | Live trading: `07_order_state_machine`, `08_pipeline_verification`, `10_safety_risk_demo`, `13_runtime_safety_showcase`, `02_etfs_deployment_loop` | See "Ch25 details" below the table | Parity 9/9 gates | Reconcile against an offline "reference tape" every cycle |
| 26 | MLOps: `01_drift_monitoring`, `02_online_drift_detection`, `03_safe_model_rollout`, `04_circuit_breakers` | See "Ch26 details" below the table | Feature PSI ≤ .043, but rolling IC fell .033 → .016 (ALERT): the model decayed while its inputs barely drifted | Thresholds are conventions; alerts form a review queue |
| 27 | Systematic edge (README) | Process is the edge: pre-registration, one look at the holdout, DSR/PBO, a hashed trial log | – | – |

**Ch07 details (3e)**
- **Preprocessing:** `SplitAwarePreprocessor` fits on train only, with winsorisation (.01, .99).
- **Triple barrier:**
  - Fixed version: TP 2%, SL 1%, 20 bars.
  - ATR version: TP 1×ATR(14), SL 0.5×ATR.
  - Close-only touch checks flatter labels: booked +2.00% vs realised +2.48%.
- **Trend scanning:** OLS slope over windows of 5–20 bars. Use the slope's sign only; a shuffled driftless path is "significant" 99% of the time.
- **MFE/MAE** over H bars, using Wilder ATR. SPY 21-day MAE: median 1.98%, p95 10.7%.
- **Signal evaluation:**
  - IC per date (Spearman), ICIR = mean/std.
  - HAC standard errors with lag L = max(h−1, ⌊4(T/100)^{2/9}⌋).
  - Effective sample size for overlapping labels: N_eff ≈ N/(H+1).
- **Multiple testing:**
  - BH (FDR) and Holm (FWER), fed with HAC p-values.
  - Rademacher anti-serum.
  - Harvey-Liu-Zhu threshold t > 3.
  - DSR, PBO, MinTRL.
- **Results seen:**
  - ETF momentum IC: HAC t 1.44 vs naive t 5.06.
  - Real ETF search: 13 features, **0 survive BH/Holm**.
  - Simulated factor zoo: naive t > 2 gives FDR .44.
  - MinTRL at Sharpe 1.0 with 10 trials: 121 years.
- **Lessons:** overlapping labels inflate t-statistics about 4.7×. An |IC| of 0.10 or more should be presumed to be leakage.

**Ch09 details (3e)**
- **Structural breaks:** PELT with min_size 60, refit every 63 bars.
- **Fractional differencing:** FFD threshold 1e-4; fixed d of 0.4 for equities.
- **Kalman:** local linear trend fitted by maximum likelihood.
- **Spectral:** FFT and Welch; wavelets are research-only.
- **Path signatures:** depth 3, window 20.
- **ARIMA:** one-step forecasts.
- **GARCH:** α .169, β .799 on SPY.
- **HAR:** `RV_{t+1} = c + β_d RV_d + β_w RV_5 + β_m RV_22`.
- **Regimes:** 2-state HMM (use filtered probabilities, never Viterbi); Wasserstein k-means.
- **Results:** HAR beats GARCH (RMSE .061 vs .084); log-vol Hurst 0.11 ("rough"); 44% of AAPL's daily variance is overnight; spectral entropy 5D IC −0.12.

**Ch16 details (3e)**
- **Engine mechanics:** signal at the close, weights shifted so fills happen at the next open, sells before buys, cash floored at zero.
- **Parity:** an ml4t-backtest vs vectorbt / backtrader / zipline / LEAN parity audit passed 17 of 17 required pairs.
- **Sharpe inference:**
  - Standard error = √((1 + SR²/2)/T).
  - Mertens variance = (1/T)[1 − γ₃SR + ((γ₄ − 1)/4)SR²].
  - Lo autocorrelation adjustment; PSR; MinTRL.
- **Deflated Sharpe:** DSR = Φ((SR̂ − SR₀)√(T−1)/√(1 − γ₃SR̂ + ((γ₄ − 1)/4)SR̂²)), with SR₀ = √V[SR]·[(1 − γ)Φ⁻¹(1 − 1/N) + γΦ⁻¹(1 − 1/(Ne))].
- **RAS (Rademacher Anti-Serum, Paleologo):** a lower bound θ ≥ θ̂ − 2R̂ − 3√(2ln(2/δ)/T) − √(2ln(2N/δ)/T).
- **Cost sensitivity:** a grid from 0 to 150 bp per leg, with break-even.
- **Results seen:**
  - Vectorized vs engine: 211% vs 186% total return despite 0.997 daily-return correlation, because the vectorized version assumes free daily rebalancing.
  - DSR at Sharpe 2.0 falls from 97.7% (N = 1) to 18.4% (N = 100).
  - In a 30-strategy search a no-edge strategy reaches PSR 93.5%.
  - Break-even 162 bp at turnover 4.67×.
- **Lessons:** return correlation is a useless parity check; count every trial; report the whole cost curve, not one net number.

**Ch18 details (3e)**
- **Cost taxonomy:** IBKR $0.0035/share; borrow 40–1,000 bp/yr; breakeven alpha = turnover × one-way bp.
- **Spread estimators:**
  - Roll: 2√(−cov).
  - Corwin-Schultz high-low estimator, with 20-day windows.
  - No Abdi-Ranaldo estimator.
- **Impact:** square-root model I = ησ√(Q/V). η is assumed: 0.05 for FX up to 0.30 for crypto, and 0.12 for NASDAQ-100.
- **Execution:** TWAP and VWAP. Almgren-Chriss trajectory x_k = X·sinh(α(N−k))/sinh(αN).
- **Cost cliff:** crossing stack 9.47 bp one-way, worked stack 5.58 bp, passive 0.57 bp.
- **Results seen:**
  - NASDAQ-100 median half-spread 4.07 bp.
  - VWAP schedule −1.8 bp vs day VWAP, TWAP +0.45 bp.
  - Daily rebalancing at 23× turnover: net Sharpe .33 vs monthly .67.
  - A levered long-short book goes from Sharpe 0.47 to −0.10 once financing is included.
- **Lessons:** η is not identifiable without your own fills; financing sinks levered books.

**Ch25 details (3e)**
- **Order state machine:** 10 states, including PENDING_CANCEL and fill-before-ack; illegal events raise.
- **SafeBroker limits:** maximum order shares and value; maximum position and exposure; orders per minute; maximum daily loss with a **persisted kill-switch latch**; stale data (maximum seconds); duplicate-order window; allow/block lists.
- **Startup reconciliation:** a mismatch is a hard stop.
- **Shadow mode:** a virtual portfolio tracks positions while the real broker stays flat.
- **Backtest-vs-live parity:** 9 gated tests with tolerance 1e-10; the result is SKIP, never a silent pass, when the live side produces nothing.

**Ch26 details (3e)**
- **Drift monitoring:** PSI WATCH .10 / ALERT .25; K-S only counts with PSI ≥ .02; IC drop WATCH .005 / ALERT .01 over 63 sessions; MSE +5% / +10%.
- **Online detectors:** ADWIN-style (21+21 bars, z 1.4, cooldown 21); DDM with 1.5σ warning and 2σ drift.
- **Promotion gate:** ΔSharpe ≥ .2, p ≤ .1, at least 63 sessions, signal correlation ≥ .3, position agreement ≥ .3, drawdown ratio ≤ 1.25.
- **Circuit breakers:**

| Breaker | Trip condition | Recovery timeout |
|---|---|---|
| Drawdown | 10% from peak | 4 h |
| Daily loss | −2% | 1 h |
| Consecutive losses | 5 losing sessions | 30 min |
| Latency | above 100 ms | 5 min |

  These breakers moved between CLOSED, OPEN and HALF_OPEN states. The drawdown breaker re-tripped 31 times in the simulation, so it needs a manual-reset policy.

**3e utilities (I checked the code).**
- `utils/cv_splits.py` wraps `ml4t.diagnostic.WalkForwardCV`. That library is not in the repo, so its internals are UNVERIFIED.
- The splits are walk-forward, configured from `setup.yaml` (for example, ETFs use 8 folds of 10 years train / 1 year validation, with a holdout from 2024-01-01 to 2025-12-31).
- The label buffer (purge) is counted in **trading sessions**: "21D" is passed to the library as the integer 21.
- `_purge_holdout_touching_validation` drops validation rows whose label endpoint reaches the holdout.
- There is no embargo in walk-forward mode.
- `modeling.py` fits the imputer and scaler per fold on train only. The final holdout retrain ends one label buffer before the holdout starts.

### Case studies (3e, `case_studies/*/config/setup.yaml`)

| Case | Cadence / label | Costs | Validation → holdout Sharpe | Key lesson |
|---|---|---|---|---|
| nasdaq100_microstructure | 15-minute bars, fwd_ret_15m (16-minute buffer), next-bar fill | $0.0035/share plus measured half-spread; median round trip 6.16 bp | 2.42 → 1.32 | Beta 0.86 and alpha t 1.48 (not significant); DSR negative. Lead signal breaks even at **6.95 bp/leg**; positive configurations traded 19.8× less; risk overlays cost −4.67 Sharpe; r1m reversal is the strongest feature (IC −.012) |
| etfs | Daily data, monthly decisions, fwd_ret_21d | Median round trip 6.29 bp | 1.02 → 1.31 | Moves are 46× costs; IC-to-Sharpe rank correlation only .105; tight stops (trailing 1–3%) cut Sharpe from .83 to about .2 |
| us_equities_panel | Daily, fwd_ret_1d, next open | 5–20 bp per leg | 1.05 → **−2.29** (max drawdown −82%) | Daily reversal alpha decayed after 2009; about 100% daily turnover is fragile |
| crypto_perps_funding | 8-hour | 2/4 bp | 1.67 → −0.83 | Expected best Sharpe from noise (4.16) exceeded the selected one |
| cme_futures | Weekly | $2 + 1 tick | 1.08 → −0.15 | – |
| fx_pairs | Daily | 1–8 bp | 0.31 → 0.77 (CI spans 0) | – |
| sp500_options | Weekly straddles | 2–5% of premium | – → 0.59 | Costs exceed the variance risk premium |
| sp500_equity_option_analytics | Weekly | 13 bp round trip | 2.61 → 1.32 | – |
| us_firm_characteristics | Monthly | 5–20 bp | 3.58 → 2.74 | The only clean survivor (fundamentals) |

---

## Part 2. Strategy catalogue (the multi-strategy menu)

| # | Strategy | Signal logic | Horizon | Universe | Data needed | Source |
|---|---|---|---|---|---|---|
| 1 | Cross-sectional momentum (12-1, 6-1) | Rank `P_{t−21}/P_{t−252} − 1`; long the top quintile or top-K | Monthly | Equities, ETFs | Daily OHLCV | 2e ch04; 3e ch06/01, etfs |
| 2 | Vol-scaled / risk-adjusted momentum | `r_L/(σ_L√252)`; top 3 of 10 ETFs, plus a macro gate | Monthly | ETFs, indices | Daily OHLCV (macro optional) | 3e ch16/01 |
| 3 | Short-term reversal / mean reversion | Long the bottom, short the top of `(r21 − mean252)/std252`, or `−r_1d` | Weekly or daily | Liquid equities | Daily OHLCV | 2e ch04/05; 3e us_equities (decayed) |
| 4 | Intraday reversal | Lagged 1–4 minute returns, STOCHRSI and CCI are negatively predictive | 1–15 minutes | Large caps | Minute OHLCV | 2e ch12/10; 3e NASDAQ-100 (cost-bound) |
| 5 | 52-week-high/low proximity | `dist_52w_low`, `dist_52w_high` | Monthly | ETFs, equities | Daily OHLCV | 3e ch08/05 (only BH survivor) |
| 6 | Volatility-ranked (low-vol / NATR) | Rank `vol_252d` or `natr_14` | Monthly | ETFs, equities | Daily OHLCV | 3e ch08/05 |
| 7 | Cointegration pairs / stat-arb | Johansen AND Engle-Granger; Kalman hedge ratio; z over 2×half-life; enter at |z| > 2, exit at 0; −20% stop | Days to weeks | Stock vs sector ETF/index | Daily close | 2e ch09/05–07; 3e ch09/14 |
| 8 | ML cross-sectional ranker (Ridge / LightGBM) | Predict fwd_ret_h from roughly 50 technical features; long top-K (short bottom-K) | 1–21 days | Panel | Daily OHLCV | 2e ch07/11/12; 3e ch11–12 |
| 9 | Intraday GBM ranker | Next-bar return from minute features | 1–15 minutes | Index constituents | Minute OHLCV (+quotes) | 2e ch12/11; 3e NASDAQ-100 |
| 10 | 101 Formulaic Alphas | Price/volume rank formulas, e.g. #101 `(c−o)/(h−l)` | Days | Large panel | Daily OHLCV | 2e ch24/03 |
| 11 | Triple-barrier / meta-labelling | A primary direction model plus a secondary act/size model | Bars to days | Any | OHLCV | 3e ch07/03 |
| 12 | Trend-following with filters | Dual moving average; price vs 200-day MA; regime gate | Days to weeks | Indices, ETFs | Daily | 3e ch25/01, ch09/11 |
| 13 | RSI threshold (30/70) | Long below 30, exit above 70 | Days | Single asset | Daily | 3e ch16/03 (lost: −25% vs buy-and-hold +463%) |
| 14 | Latent-factor / eigenportfolio | PCA or CAE factor premia mapped to assets | Monthly | 50+ assets | Daily returns | 2e ch13; 3e ch14 |
| 15 | HRP / risk-parity allocation of any signal | HRP bisection on √((1−ρ)/2) | Rebalance cadence | Multi-asset | Returns | 2e ch13; 3e ch17/06 |
| 16 | Conformal-sized top-K | Weight ∝ 1/conformal interval width | Monthly | ETFs | Model residuals | 3e ch17/07 (ETFs .568 vs equal weight .541) |
| 17 | News / text sentiment and novelty | Embedding surprise × sentiment | 1–20 days | Stocks with news | News text | 3e ch10 (IC ≈ 0) |
| 18 | Firm characteristics | 57 fundamentals, GBM | Monthly | All stocks | Fundamentals | 3e us_firm_characteristics (best survivor) |
| 19 | Funding / carry / options VRP | Funding rate, futures curve, IV − RV | 8 hours to weekly | Crypto, futures, options | Derivatives data | 3e case studies |
| 20 | RL execution | PPO / Almgren-Chriss slicing | Intraday | Order execution | Volume profile | 3e ch18/21 |

---

## Part 3. Feature catalogue (formulas)

**Momentum and trend**
- `ret_h = P_t/P_{t−h} − 1` for h in {1, 5, 10, 21, 42, 63, 126, 252}.
- Geometric version: `(1 + clip(r))^(1/h) − 1`.
- Skip-recent: `P_{t−1}/P_{t−21} − 1`; 12-1 = `P_{t−21}/P_{t−252} − 1`.
- `momentum_L = r_L − r_1`; acceleration = `r_short − r_long`.
- Risk-adjusted: `sharpe_h = r_h/(σ_h√252)`.
- Trend: `(P − SMA21)/ATR21`; rolling OLS slope × n/mean P; `dist_to_ma_atr = (P − MA50)/ATR14`; `sma_ratio_50/200`, `ema_ratio_26`.
- Oscillators: MACD 12/26/9; PPO(12, 26); ADX/ADXR(14); AROONOSC(25 in 3e, 14 in 2e); MOM; ROC; CMO; TRIX.
- Hurst(100).
- Trend scan: sign of the best-|t| slope over windows of 5–20 bars.
- Kalman slope.
- 52-week distances: `dist_52w_high/low`.

**Mean reversion**
- Reversal: `−r_1d`, z-scored over 63 days.
- MeanReversion factor: `(r21 − mean252(r21))/std252`.
- RSI(14, Wilder) = 100 − 100/(1+RS), plus 7/10/21 variants.
- Bollinger: `%b(20, 2)`, `log1p((up − c)/up)`, `log1p((c − low)/c)`, squeeze `(up − low)/c`.
- CCI(14/21); STOCH(14, 3, 3); STOCHRSI(14, 14, 3); WILLR(14); ULTOSC(7, 14, 28).
- Pairs spread z-score; half-life = −ln2/β.
- Fractional differencing with d ≈ 0.4.
- Many 101 alphas, e.g. #12 and #33.

**Volatility**
- Close-to-close `σ√252` over 21/63/126/252 days.
- Parkinson `(lnH − lnL)²/(4ln2)`.
- Garman-Klass `½(lnH/L)² − (2ln2 − 1)(lnC/O)²`.
- Rogers-Satchell; Yang-Zhang (includes the overnight gap; formula not shown in the repo).
- ATR(14, Wilder); NATR.
- `vol_ratio = σ10/σ63`; 252-day volatility percentile; vol-of-vol (21, 21).
- GARCH(1,1) conditional σ; HAR-RV (1/5/22).
- Realized variance, bipower variation, jump share.
- Choppiness(14); variance ratio VR(5).
- VaR/CVaR95 over 63 days; downside deviation; `max_dd_63/126`.

**Volume and liquidity**
- Dollar volume and its log; relative volume `V/SMA21(V)`; volume z-score of log V over 21 days.
- OBV (normalised, z-scored over 63 days); AD; ADOSC(3, 10); MFI(14).
- Amihud `mean(|r|/$V)·1e6`; Kyle-λ ratio `mean(|r|/(V/V̄))`; Roll spread `2√(−cov(ΔP_t, ΔP_{t−1}))`.
- Corwin-Schultz high-low spread.
- VWAP distance using typical price.
- Order-flow imbalance `(Vb − Vs)/(Vb + Vs)` (lag at least 1 bar). From OHLCV, use BOP `(c − o)/(h − l)` as a proxy.
- Turnover; `turn_std`; `ill`.

**Cross-sectional and structural**
- Rank/N; z-score; robust z `(x − med)/(1.4826·MAD)`.
- Beta = Cov/Var over 60–63 days; residual momentum `r − βr_m`.
- Rolling FF5 betas (21/63/252).
- Peer and sector z-scores; sector-relative quintiles.
- Correlation to the index; PCA loadings.

**Calendar and regime**
- Minute of session; weekday; month as sin/cos; time to event.
- 2-state HMM filtered probability; PELT sessions-since-break.
- Volatility × trend 4-state grid.

**Fundamental, alternative and text (need data AlgoSharp lacks)**
- Fundamentals: P/E, B/M, 57 Chen-Pelger-Zhu characteristics, accruals, and so on.
- Macro: yield curve slope; FRED series with publication lags.
- Alternative: 13F holdings, insider filings (Form 4), COT.
- Text: FinBERT sentiment, news novelty, filing `narrative_change`.
- Derivatives: options IV, risk reversal, VRP; futures carry; crypto funding.

---

## Part 4. Validation and backtesting best practices

| Practice | Rule | Where taught |
|---|---|---|
| Point-in-time data and survivorship | Join on availability or announcement date; lag in rows; repair returns before measuring survivorship; leak test with ratio correlation | 3e ch02/14–15, ch04; 2e ch01 |
| Label definition | Anchor end-of-day signals at the next open; triple barrier must use high/low; N_eff ≈ N/(H+1) | 3e ch07/03 |
| Purged walk-forward | Gap of h **sessions** between train end and validation start; seal the holdout by label endpoint | 3e ch06/02, utils/cv_splits.py; 2e utils.py |
| Embargo and CPCV | An embargo is needed only when training follows test (k-fold or CPCV); CPCV gives a distribution of paths | 3e ch06/02 (CombinatorialCV(6, 2)) |
| Nested CV for hyperparameters | Non-nested CV inflated IC by 391% | 3e ch11/04; ch12/07 |
| Fold-local preprocessing | Fit scaler, imputer, winsor limits, HMM, GARCH and fractional d on train only; use filtered outputs, never smoothed | 3e ch07/02, ch09, modeling.py |
| IC inference | Per-date Spearman IC; HAC with L = h−1; block bootstrap | 3e ch07/05–06 |
| Multiple testing | BH/Holm on HAC p-values; t > 3; Rademacher (RAS); log every trial | 3e ch07/07, ch16/13 |
| Deflated Sharpe, PSR, MinTRL, PBO | DSR formula in Part 1b; PBO via CSCV (≈0.5 means no edge) | 3e ch16/11–12; 2e ch08 (E[max] only) |
| Realistic fills | Signal at close of t, fill at open of t+1 (or next bar); never same-bar close | 3e ch16/01, ch16/07 |
| Cost model plus sensitivity | Commission + half-spread + square-root impact; report the 0–150 bp curve and break-even; check turnover | 3e ch16/14, ch18; 2e ch05 (Zipline settings) |
| Engine parity | Compare fills and equity, not return correlation | 3e ch16/06, ch16/18 |
| Overlays | Test stops and targets against "no overlay"; the default is none | 3e ch19/02 and /11, ch20/07 |
| Attribution | Regress on the benchmark; report beta and alpha t | 3e NASDAQ-100 case study, ch19/04 |
| Holdout discipline | One look, pre-registered gates, hashed run registry | 3e ch20/08, ch27 |
| Live parity, drift and breakers | See the ch25 and ch26 details in Part 1b | 3e ch25–26 |

---

## Part 5. What transfers to NSE equities and indices with Angel One OHLCV (1-minute to daily, no fundamentals)

**Transfers directly (OHLCV only)**
- Every feature in the momentum, mean-reversion, volatility, volume and cross-sectional groups of Part 3.
- TA-Lib factor sets (2e ch24/02). The 82 implemented 101 alphas (VWAP can be computed properly from 1-minute bars instead of the OHLC/4 proxy).
- OHLC spread estimators (Corwin-Schultz, Roll) as cost proxies.
- HAR, GARCH and HMM volatility and regime features.
- Rolling beta to NIFTY 50 or the sector indices, and residual momentum.
- Bars and labels:
  - Volume and dollar bars built from 1-minute bars (true tick bars need tick data).
  - Triple-barrier and MFE/MAE labels.
  - Jump detection on 5-minute bars (RV, BV, Lee-Mykland).
- Strategies: 1–8, 10–16 from Part 2.
  - **Pairs:** stock vs sector index (e.g. SBIN vs NIFTY PSU Bank) or same-sector pairs.
  - **Momentum ranking:** NIFTY 100/200 constituents or sector indices.
- The whole validation stack in Part 4, and the ch25/26 production patterns.

**Needs data AlgoSharp doesn't have**
- True order-flow imbalance, Lee-Ready, microprice, depth imbalance, Kyle-λ regression and VPIN. These need tick or quote data, or L2 snapshots.
  - Angel One SmartAPI's websocket depth (best 5) could approximate depth imbalance (UNVERIFIED for your subscription).
  - AlgoSharp's current `buy_qty/sell_qty` ratio is only a crude snapshot, not a validated feature.
- Fundamentals: P/E, characteristics, firm-characteristics strategy (18).
- Text and news sentiment (17); 13F/insider data. The Indian analogues, SAST/insider disclosures, would need separate scraping.
- Options IV, VRP and risk reversal (19). NSE F&O option chains would be needed, plus India VIX as a time series. Today AlgoSharp hard-codes VIX.
- Macro: RBI rates and the G-sec curve. USD/INR is currently also hard-coded.
- **Survivorship-free NSE universe history** and corporate-action adjustment. Angel One historical candles: adjustment status UNVERIFIED. This is critical for any backtest more than a year long; see 3e ch02.

**Cost reality for NSE intraday (MIS) — UNVERIFIED rates, confirm against Angel One's current charge sheet**
- **Indicative components:**
  - Brokerage: about ₹20 or 0.03% per order, whichever is lower.
  - STT: 0.025% on the sell side.
  - NSE transaction charge: about 0.003%.
  - SEBI fee: about 0.0001%.
  - Stamp duty: 0.003% on the buy side.
  - GST: 18% on brokerage plus transaction charges.
- **Indicative total:** on a ₹10k position that is about ₹9–11 per round trip, roughly **9–11 bp**, before spread and slippage (likely another 2–10 bp on mid caps over 5-minute bars).
- **How that compares with ML4T:**
  - The NASDAQ-100 15-minute strategy broke even at about 7 bp per leg.
  - The 2e 1-minute GBM edge died at 0.3 bp.
  - In 3e, every 15-minute-to-1-hour cadence was negative under quote-aware costs.
- **Implication:** high-turnover intraday scoring on high-ATR mid caps is the hardest possible setting. Daily or swing horizons (momentum, 52-week-high, low-vol ranking, pairs) are where ML4T's evidence says an edge survives. An intraday book needs fewer trades and bigger expected moves per trade. ATR% ≥ 3 helps only if the hit rate holds net of costs.

---

## Part 6. AlgoSharp vs ML4T

### Concrete issues in the current code

Files are under `/home/sharath-probots/Documents/github/SHARPWAR-AlgoSharp/apex_terminal/`.

1. **`app/services/backtest/engine.py` reports fake metrics.**
   - `_calculate_metrics` hard-codes `win_rate=0.5, profit_factor=1.5, max_drawdown=5.0, sharpe_ratio=2.1` (lines 402–411). Any backtest result shown to a user is fiction.
   - It only instantiates `VWAPCrossover`, never `AlgoSharpCore`.
   - Fills are at the close of the bar that generated the signal (look-ahead per 3e ch16/01).
   - P&L is long-only: SELL signals open a short in the strategy, but the engine only closes longs.
   - Zero costs; equity is updated only on exits; `trades=[]` is returned.
2. **No cost or slippage model anywhere in `app/`.** I grepped for brokerage, STT and slippage and found nothing.
3. **`AlgoSharpCore` reads the wall clock.**
   - It uses `datetime.now()` for the trade window, cooldown and square-off, not `candle.timestamp`. It cannot be replayed deterministically, and the timezone is assumed.
4. **Exit logic counts ticks, not time.**
   - The stagnation exit counts *ticks*: `STAGNANT_CHECKS=6`, with `check_count` incremented in `on_tick`. A trade is closed about 6 ticks after entry unless it has covered 30% of the way to target. The docstring says 30 minutes.
   - The sell-wall exit likewise fires on 3 consecutive tick-level `ask_qty` increases, which is noise-level.
5. **VWAP is wrong.**
   - `indicators.vwap` is a cumulative sum over the whole frame. On the intraday buffer (the last 75 candles, i.e. `tail(INTRADAY_CANDLES)`) it is a rolling window that spans sessions, not session-anchored. On the daily frame it is a 90-day VWAP.
   - `VWAPCrossover` accumulates `tick.volume`. If the feed reports cumulative day volume, VWAP is double-counted (UNVERIFIED, depends on the tick mapping).
6. **RSI and ATR use `ewm(span=n)` (α = 2/(n+1)), not Wilder (α = 1/n).** Values won't match TradingView or TA-Lib, so the 40/65/70 RSI thresholds are mis-calibrated.
7. **`detect_trend` is almost never true.** It requires all 10 bars to make strictly monotone HH and HL. The 20-point "intraday trend" layer (and the beta and flag-related terms) is therefore nearly inert. Use a regression slope sign or trend scanning instead (3e ch07/03).
8. **The score is uncalibrated.**
   - The maximum buy score is about 183, so `confidence = score/100` can exceed 1.0.
   - `pct_chg` is counted twice (+15 and +20).
   - "Relative strength" is absolute % change, not change relative to NIFTY.
   - The threshold of 60 and every weight are untested trials, i.e. multiple-testing exposure.
   - **Default VIX 18.0 equals `VIX_HIGH_THRESHOLD` 18.0**, so by default every signal gets +5 and a 1.2× wider target.
9. **Supply and demand zones are loose.**
   - `_count_touches` counts the defining candle itself, so `min_touches=2` means just one other touch.
   - The buffer is `tolerance × zone width` (tiny), not a fraction of price.
10. **Order and position state are fragile.**
    - `_position` is set before any fill.
    - On reject or cancel it is cleared only if `order.price ≈ entry`. For MARKET orders the price is likely None, so the position never clears and the strategy goes silent.
    - There is no order state machine or reconciliation (3e ch25/07).
11. **No validation of any rule.** No labels, IC, walk-forward, holdout, DSR or trial log. Risk/exit rules (1.5×ATR stop, 1.5R target, beta haircuts) are untested. ML4T found stop/target overlays usually *hurt* (3e ch19/11, ch20/07).

### Top 10 improvements, ordered by value

| # | Improvement | What to build | ML4T reference |
|---|---|---|---|
| 1 | **Replace the backtester with an honest event-driven engine** | Replay `AlgoSharpCore` (and every strategy) through the same `on_candle`/`on_tick` code with an injected clock. Fill at the next bar's open. Long and short P&L; mark-to-market equity every bar. Real metrics: Sharpe with standard error, max drawdown, win rate on closed trades, profit factor, turnover, exposure. Delete the hard-coded metrics | 3e ch16/01, /04, /09, ch25/01 (same class for backtest and live); 2e ch05/03 (pyfolio stats) |
| 2 | **NSE cost model and cost-sensitivity curve** | Per-order brokerage, STT, exchange, SEBI and stamp duty, GST, plus a half-spread estimated with Corwin-Schultz from OHLC, plus square-root impact for mid caps. Report net vs gross, break-even bp and the curve from 0 to 50 bp. Kill any configuration whose break-even is below about 15 bp per round trip | 3e ch18/01–03, /11; ch16/14; ch20/06; NASDAQ-100 case study (break-even 6.95 bp) |
| 3 | **Turn the score into measured signals** | Build labels (fwd_ret over N bars; ATR triple barrier using high/low). Compute per-date IC / hit-rate of each score component with HAC t-statistics, across the whole universe, on years of 5-minute and daily history. Drop components with no edge | 3e ch07/03, /05, /06; ch08/05 (feature selection pipeline) |
| 4 | **Purged walk-forward with a sealed holdout** | Folds count sessions; purge = label horizon in bars or sessions; nested inner loop for the threshold and weights; one final holdout look | 3e ch06/02, utils/cv_splits.py, ch11/04; 2e utils.py MultipleTimeSeriesCV |
| 5 | **Trial log plus overfitting statistics** | Log every parameter or rule variant. Report DSR, PSR, MinTRL and PBO before going live. With 15+ hand-set weights the bar is high (Sharpe 2.0 has DSR 18% at N = 100) | 3e ch07/07, ch16/11–13; 2e ch08/01 |
| 6 | **Fix indicator correctness and make features causal** | Session-anchored VWAP from 1-minute bars; Wilder RSI and ATR; trend from slope sign; time-based stagnation and sell-wall rules; relative strength vs NIFTY or sector; live VIX and USD/INR feeds instead of constants; unit tests against TA-Lib | 3e ch08/01, ch07/04 (Wilder), ch02/14 (leak test) |
| 7 | **Move to cross-sectional ranking and longer horizons** | Rank the 40-stock universe each bar or day on validated features (momentum 12-1/6-1, 52-week distance, NATR/vol rank, short-term reversal, beta-residual momentum); trade the top-K; consider daily/swing alongside MIS. Optionally Ridge or shallow LightGBM with MAE loss instead of hand weights | 3e ch11, ch12/12, ch20/04 (15-minute median Sharpe −6.29 vs daily 0.17); 2e ch12; case_studies/etfs |
| 8 | **Validate exits and sizing empirically** | MAE/MFE distributions per symbol to set stops; test 1.5×ATR / 1.5R / stagnation / sell-wall rules against "no overlay" and a time exit; sizing via a volatility target or fractional Kelly with a hard leverage cap | 3e ch07/04, ch19/02–03, /11, ch20/07, ch17/04 |
| 9 | **Production safety layer** | Explicit order state machine (PENDING_CANCEL, partial fills, fill-before-ack); set the position on the fill event, not on the signal; persisted kill-switch latch; stale-data rejection; per-minute order rate limit; startup reconciliation with Angel One positions as a hard stop; CI parity test (backtest vs live replay) | 3e ch25/07, /08, /10, /13 |
| 10 | **Monitoring and governance** | Daily PSI on features (0.10/0.25), rolling IC/hit-rate drop alerts, circuit breakers (drawdown with manual reset, −2% daily, 5 consecutive losses, latency); shadow-mode promotion gate before any new rule set or model goes live | 3e ch26/01–04, ch19/07 |

**Quick wins** (each a few lines, no research needed):
- Default VIX equals the threshold.
- `confidence` can exceed 1.
- Stagnation and sell-wall rules count ticks, not minutes.
- MARKET-order reject never clears `_position`.
- Fake backtest metrics.

**Not yet worth it for AlgoSharp:** deep time-series models, RL execution, GANs, RAG/knowledge graphs and agents. ML4T's own evidence is that they rarely beat Ridge or GBM and that they add overfitting risk.

---

**Artifacts:** the clones and extracted text are in `/tmp/claude-1000/s/571377139701/scratchpad/research/`: `ml4t/`, `ml4t_2e/`, `txt3e/`, `txt2e/`. The extraction script is `/tmp/claude-1000/s/571377139701/scratchpad/tools/nb2txt.py`. Nothing was written to the AlgoSharp repo.
