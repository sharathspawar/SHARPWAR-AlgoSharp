> Research report written 8 Dec 2026 from a read-only study of the upstream source. Nothing was installed or run. Paths under `/tmp/...` refer to the temporary clones used for the study; paths like `app/...` refer to `apex_terminal/` in this repo. **UNVERIFIED** marks claims not confirmed from source. See [README.md](README.md) for the synthesis and roadmap.

# Qlib and RD-Agent: source-level research and an adoption plan for AlgoSharp

**How this was done.** Both repos were shallow-cloned and only read. Nothing was pip-installed, no repo code was run, and nothing was written to the AlgoSharp repo.
- Qlib is at `/tmp/claude-1000/s/571377139701/scratchpad/research/qlib`, commit `8a16503` (2026-12-07).
- RD-Agent is at `/tmp/claude-1000/s/571377139701/scratchpad/research/rdagent`, commit `484776c` (2026-09-23).
- Paths below are relative to each repo root. "UNVERIFIED" means I could not confirm it from source.

## 0. The ten findings that matter most for AlgoSharp

1. **Qlib has no India region.**
   - Only `cn`, `us` and `tw` exist (`qlib/constant.py`, `_default_region_config` in `qlib/config.py:316-331`).
   - Daily data works if you pass a region and override `trade_unit`, `limit_threshold` and `deal_price` in `exchange_kwargs`.
   - **Minute data does not work for NSE as shipped.** Session times are hard-coded as `CN_TIME`, `US_TIME` and `TW_TIME` in `qlib/utils/time.py:18-28`, and `get_min_cal`, `time_to_day_index` and `is_single_value` raise or misbehave for any other region.
2. **Qlib's own Yahoo collector already supports India daily data and refuses India 1-minute data.**
   - India daily: `YahooCollectorIN` and `YahooNormalizeIN1d` in `scripts/data_collector/yahoo/collector.py:294-316, 645-652`.
   - India 1-minute: `YahooNormalizeIN1min._get_calendar_list` raises `ValueError("Does not support 1min")` (`collector.py:654-660`).
   - The India calendar is taken from the trading dates of `^NSEI` (NIFTY 50) (`scripts/data_collector/utils.py:40, 85-89`). That is the same approach I recommend.
3. **The default label leaves a gap of one day between prediction and trade.**
   - The label is `Ref($close, -2)/Ref($close, -1) - 1`: buy at T+1 close, sell at T+2 close (`qlib/contrib/data/handler.py:96, 155`; `docs/component/data.rst:488`).
   - The strategy trades on step T using the prediction from step T-1 (`get_step_time(trade_step, shift=1)` in `qlib/contrib/strategy/signal_strategy.py`, `TopkDropoutStrategy.generate_trade_decision`).
   - AlgoSharp trades MIS (intraday, squared off by 15:10, `app/core/trading_config.py`). It needs a different label (see §10).
4. **The backtest is long-only.** `qlib/backtest/exchange.py:899-900` has the comment `# TODO: make the trading shortable`. AlgoSharp's SHORT signals cannot be backtested in Qlib without custom code.
5. **Qlib's cost model is `max(value × rate, min_cost)`** (`exchange.py:948`). Indian per-order brokerage is usually quoted as "the lower of a flat fee or a percentage" (UNVERIFIED for Angel One). That is a `min()` rule, so you need an `Exchange` subclass, or a percentage-only approximation with `min_cost=0`.
6. **Annualisation is hard-coded to China.** `risk_analysis` uses 238 trading days and 240×238 minutes (`qlib/contrib/evaluate.py:48-56`). `PortAnaRecord` calls it with `freq` only, never `N` (`qlib/workflow/record_temp.py:514-519`). For NSE (about 248–252 days and 375 minutes per day, UNVERIFIED), recompute from `report_normal_1day.pkl` with your own `N`.
7. **`Alpha158` needs `$vwap` and the backtest needs `$change` and `$factor`.**
   - `$vwap` is used by `VWAP0` (`loader.py`, "price" block).
   - `$change` and `$factor` are in `Exchange.necessary_fields` (`exchange.py:177`).
   - Angel One candles have only `[iso_time, o, h, l, c, v]`, so these columns must be derived.
8. **RD-Agent is hard-wired to China.** Every Qlib template uses `provider_uri: ~/.qlib/qlib_data/cn_data`, `market: csi300` and `benchmark: SH000300` (`rdagent/scenarios/qlib/experiment/*_template/*.yaml`; `factor_data_template/generate.py:3`). Its bandit reward has a bug (§8.4).
9. **AlgoSharp's current backtester is a placeholder.**
   - `app/services/backtest/engine.py` hard-codes `VWAPCrossover`, charges no costs, and returns mocked metrics (`win_rate=0.5`, `profit_factor=1.5`, `max_drawdown=5.0`, `sharpe_ratio=2.1`).
   - Qlib's evaluation stack (IC, portfolio report, `risk_analysis`) is the biggest immediate gain.
10. **`AlgoSharpCore` reads the wall clock.** It calls `datetime.now()` for the trade window and cooldown (`app/services/strategy/algosharp_core.py`, `on_tick` and `on_candle`), so it cannot be replayed on history. Qlib always takes time from the trade calendar. Copy that pattern by injecting a clock.

---

## 1. Qlib architecture

### 1.1 Data layer: providers, `.bin` format, calendar, instruments

**Providers.**
- `qlib/config.py:155-175` sets the default providers: `LocalCalendarProvider`, `LocalInstrumentProvider`, `LocalFeatureProvider`, `LocalPITProvider`, `LocalExpressionProvider` and `LocalDatasetProvider`.
- `provider_uri` can be a string or a dict keyed by frequency, e.g. `{"day": ".../cn_data", "1min": ".../cn_data_1min"}` (`config.py:164-170`; used in `examples/nested_decision_execution/workflow.py:230-231`).

**On-disk layout** (`scripts/dump_bin.py`, `qlib/data/storage/file_storage.py`):

```
<qlib_dir>/
  calendars/day.txt          # one timestamp per line, "%Y-%m-%d" (day) or "%Y-%m-%d %H:%M:%S" (other freqs)
  calendars/day_future.txt   # optional, future calendar (file_storage.py:85-86)
  instruments/all.txt        # TAB-separated: SYMBOL<TAB>start<TAB>end  (no header)
  instruments/<market>.txt   # e.g. csi300.txt; a symbol may appear on several lines = several membership spans
  features/<symbol_lower>/<field>.<freq>.bin   # e.g. features/sbin/close.day.bin
```

**`.bin` format** (`dump_bin.py:_data_to_bin`, `file_storage.py:299-372`):
- Little-endian float32 (`"<f"`).
- Element 0 is the **calendar index of the first row**, stored as a float.
- The rest is one value per calendar entry from that index on. NaN means missing or suspended.
- Writing: `np.hstack([date_index, _df[field]]).astype("<f").tofile(...)`. Reading: `np.frombuffer(fp.read(4), dtype="<f")[0]` gives `start_index`.
- **Consequence: the calendar must only ever be appended to.** Inserting an earlier date shifts every index, so all `.bin` files must be re-dumped.

**Instruments.**
- `LocalInstrumentProvider.list_instruments` intersects each `(start, end)` span with the query window (`qlib/data/data.py:693-716`), then applies the `filter_pipe` (`NameDFilter`, `ExpressionDFilter` in `qlib/data/filter.py`).
- This is how point-in-time index membership, and so survivorship control, is expressed.

**Calendar resampling.**
- If the requested frequency is not on disk, `_freq_file` picks the nearest stored finer frequency and resamples (`file_storage.py:88-103, 141-144`).
- Resampling goes through `resam_calendar` → `cal_sam_minute` → `get_min_cal(region)` (`qlib/utils/resam.py:36-50`), which uses CN/US/TW session times.
- **For NSE: store every frequency you need as its own calendar (`1min.txt`, `5min.txt`, …) so resampling is never triggered.** UNVERIFIED end-to-end; needs a test.

### 1.2 Converting your own CSVs: `scripts/dump_bin.py`

**Commands:** `python scripts/dump_bin.py dump_all|dump_fix|dump_update --data_path <dir or file> --qlib_dir <out> [options]`, using `fire` (`dump_bin.py:541-542`).
- **`dump_all`**: builds the calendar as the union of all dates in all files (`_get_all_date`, `_dump_calendars`), writes `instruments/all.txt` from each file's min and max date, then the features.
- **`dump_fix`**: keeps the existing calendar and adds new symbols.
- **`dump_update`**: appends new dates. It reads the old calendar, adds dates later than the last one, appends to `.bin` files with `"ab"`, and updates the end dates in `all.txt`.

**Options** (`DumpDataBase.__init__`):

| Option | Default | Notes |
|---|---|---|
| `--freq` | `day` | Calendar format `%Y-%m-%d`; any other frequency uses `%Y-%m-%d %H:%M:%S`. |
| `--date_field_name` | `date` | |
| `--symbol_field_name` | `symbol` | |
| `--file_suffix` | `.csv` | `.parquet` also supported. |
| `--include_fields` / `--exclude_fields` | | Comma-separated. |
| `--max_workers` | 16 | |
| `--limit_nums` | | For debugging. |

**What the CSV must contain** (`docs/component/data.rst:131-196`; Exchange requirements):
- **Symbol:** a `symbol` column, or the file name is the symbol (`SBIN.csv`). Names are lower-cased for feature directories and upper-cased in `all.txt` (`dump_bin.py:get_symbol_from_file`, `save_instruments`).
- **Date:** a `date` column, parsed with `pd.to_datetime`. Duplicate dates are dropped (`_dump_bin`: `df.drop_duplicates(self.date_field_name)`).
- **Columns:**

| Column | Required? | Meaning |
|---|---|---|
| `open`, `high`, `low`, `close` | Required | **Adjusted** prices. |
| `volume` | Required | Adjusted volume. |
| `factor` | Needed for the backtest | `adjusted_price / raw_price`. Raw price = `$close/$factor`, raw volume = `$volume*$factor`. |
| `change` | Needed for the backtest | `close/prev_close - 1`; used by the float `limit_threshold` (`exchange.py:177, 294-297`). |
| `vwap` | Optional | Needed by Alpha158 `VWAP0` and the `*vwap` handlers. |
| `money`/`amount` | Optional | |

- Every column except symbol and date is dumped as a field.
- Each file is reindexed onto the global calendar (`data_merge_calendar`), so a missing day becomes NaN, which Qlib treats as suspended.
- Convention: "`open, close, high, low, volume, money and factor` will be set to NaN if the stock is suspended" (`data.rst:198`). Qlib's Yahoo normaliser also NaNs rows with `volume <= 0` (`yahoo/collector.py:408, 433`). `dump_bin` does **not** do this.
- **Reference adjustment** (`yahoo/collector.py:455-473, 491-511`):
  - `factor = adjclose/close`, forward-filled.
  - Prices are multiplied by `factor`; volume is divided by it.
  - Then everything except `change` and `adjclose` is divided by the first valid close, so the first-day close is 1. This is consistent because `factor` is rescaled too.
- Trade-unit rounding converts back to raw shares: `(deal_amount*factor + 0.1)//trade_unit*trade_unit/factor` (`exchange.py:761-784`).
- **Health check:** `scripts/check_data_health.py check_data --qlib_dir ... [--freq 1min]` checks missing data, large jumps, missing OHLCV and missing `factor` (`data.rst:200-240`).

### 1.3 Expression engine and operators (`qlib/data/ops.py`)

- Fields are written as `$field`. All operators are **per instrument, along time**. Cross-sectional work is done by processors (§2.3), not operators.
- **`Rolling` uses `min_periods=1`** (`ops.py:742-750`). Early windows are computed on partial data rather than NaN. Mind this at the start of each series.
- `N=0` means expanding. A float `0<N<1` means an EWM with `alpha=N`.
- `Ref(x, N)` is `shift(N)`. **A negative N looks into the future**; it is used only for labels (`ops.py:781-811`).

**Registered `OpsList`** (`ops.py:1566-1616`):

| Group | Operators |
|---|---|
| Element-wise | `Abs`, `Sign`, `Log`, `Mask`, `Not`, `ChangeInstrument` |
| Pair arithmetic and logic | `Power`, `Add`, `Sub`, `Mul`, `Div`, `Greater` (element-wise max), `Less` (element-wise min), `Gt`, `Ge`, `Lt`, `Le`, `Eq`, `Ne`, `And`, `Or`, `If` |
| Rolling | `Ref`, `Mean`, `Sum`, `Std`, `Var`, `Skew`, `Kurt`, `Max`, `Min`, `IdxMax`, `IdxMin`, `Quantile`, `Med`, `Mad`, `Rank` (rolling percentile), `Count`, `Delta`, `Slope`, `Rsquare`, `Resi`, `WMA`, `EMA` |
| Pair rolling | `Corr`, `Cov` |
| Other | `TResample`, `Feature`, `PFeature`; `P` and `PRef` (point-in-time) are registered at `ops.py:1682`; custom ops via `qlib.init(custom_ops=[...])` (`config.py`, `MODE_CONF.client.custom_ops`) |

**High-frequency custom ops** (`qlib/contrib/ops/high_freq.py`): `DayCumsum`, `DayLast`, `FFillNan`, `BFillNan`, `Date`, `Select`, `IsNull`, `IsInf`, `Cut`. `DayCumsum` calls `time_to_day_index`, so it is CN/US/TW only.

### 1.4 Handlers, datasets and processors

**`DataHandlerLP`** (`qlib/data/dataset/handler.py:392-610`) produces three views:
- `DK_R` is raw, `DK_I` is for inference, `DK_L` is for learning.
- `PTYPE_A` ("append", the default): `raw → shared → infer_processors → _infer → learn_processors → _learn`.
- `PTYPE_I` ("independent"): learn and infer each branch from the shared data.
- Processors marked `is_for_infer()==False` (e.g. `DropnaLabel`) are skipped for inference, so the latest rows, whose labels are still NaN, can be predicted.

**`DatasetH`** (`qlib/data/dataset/__init__.py:72-270`):
- `segments={"train":(s,e),"valid":(s,e),"test":(s,e)}`.
- `prepare(seg, col_set, data_key)`. Models train on `DK_L` and predict on `DK_I` (e.g. `qlib/contrib/model/gbdt.py:36, 96`).

**`TSDatasetH`** (`__init__.py:642-720`):
- Builds `[step_len, features]` windows from the tabular data, with `DEFAULT_STEP_LEN = 30`.
- Extends the slice backwards by `step_len` and uses `TSDataSampler` with `fillna_type` none, ffill or ffill+bfill.
- Used by the `*_ts.py` models.

**Data loaders:**
- `QlibDataLoader` takes a `{"feature": (exprs, names), "label": (exprs, names)}` config.
- `StaticDataLoader` loads a pickle or parquet file.
- `NestedDataLoader` combines several loaders (used by RD-Agent).

### 1.5 Models

- The base interface is `Model.fit(dataset)` and `predict(dataset, segment)` in `qlib/model/base.py`. `ModelFT` adds `finetune`.
- Implementations are listed in §3.

### 1.6 Strategies, executors and backtest

- **Strategy:** `BaseStrategy.generate_trade_decision` (`qlib/strategy/base.py`).
- **Executors** (`qlib/backtest/executor.py`):
  - `SimulatorExecutor(time_per_step, generate_portfolio_metrics)`.
  - `NestedExecutor(time_per_step, inner_executor, inner_strategy)` for multi-level decisions, e.g. day → 30min → 5min in `examples/nested_decision_execution/workflow.py:161-200`.
- **`backtest()`** (`qlib/backtest/__init__.py:217-276`):
  - Signature: `backtest(start_time, end_time, strategy, executor, benchmark="SH000300", account=1e9, exchange_kwargs, pos_type)`, which runs `backtest_loop`.
  - Returns `portfolio_metric_dict` (per frequency: `report_normal` with columns return, cost, turnover, account, cash, bench, value, plus positions) and an indicator dict.
- **Benchmark:** a string benchmark is computed as `$close/Ref($close,1)-1` of that instrument, NaN filled with 0 (`qlib/backtest/report.py:~113-120`). **The NIFTY 50 bars must therefore exist as an instrument.**

### 1.7 Workflow (`qrun`) and recorder

- **`qrun config.yaml`** is `qlib/cli/run.py:workflow(config_path, experiment_name="workflow", uri_folder="mlruns")`. It supports `BASE_CONFIG_PATH` inheritance (`run.py:86-132`).
- **YAML sections:** `qlib_init`, `task.model`, `task.dataset`, `task.record` (a list), plus anchors such as `port_analysis_config`.
- **`task_train`** (`qlib/model/trainer.py:50-81`):
  1. `init_instance_by_config` for the model and dataset, then `model.fit(dataset, reweighter)`.
  2. `R.save_objects(params.pkl=model)`, and the dataset with `dump_all=False`.
  3. Replace the `<MODEL>` and `<DATASET>` placeholders, then call `record.generate()` for each record.
- **Records** (`qlib/workflow/record_temp.py`):
  - `SignalRecord` writes `pred.pkl` and `label.pkl`. **The label comes from `DK_R`, i.e. the raw, unnormalised label** (`:179-195`).
  - `SigAnaRecord` writes IC, ICIR, Rank IC and Rank ICIR, plus long-short if `ana_long_short`.
  - `PortAnaRecord` writes `report_normal_<freq>.pkl`, `positions_normal_<freq>.pkl` and `port_analysis_<freq>.pkl`, and logs metrics such as `1day.excess_return_with_cost.annualized_return`.
  - Also `HFSignalRecord` and `MultiPassPortAnaRecord`.
- **Recorder:** `MLflowRecorder` (`qlib/workflow/recorder.py:257`). Artifacts are pickles, and `load_object(..., trusted=...)` gates unpickling (`recorder.py:96, 423`).

---

## 2. Alpha158 and Alpha360

### 2.1 Alpha158 (`qlib/contrib/data/loader.py:Alpha158DL`; config in `handler.py:Alpha158.get_feature_config`)

The handler config is `{"kbar": {}, "price": {"windows": [0], "feature": ["OPEN","HIGH","LOW","VWAP"]}, "rolling": {}}`. **That gives 9 + 4 + 29×5 = 158 features.**

**K-bar features (9):**

| Name | Expression |
|---|---|
| KMID | `($close-$open)/$open` |
| KLEN | `($high-$low)/$open` |
| KMID2 | `($close-$open)/($high-$low+1e-12)` |
| KUP | `($high-Greater($open, $close))/$open` |
| KUP2 | `($high-Greater($open, $close))/($high-$low+1e-12)` |
| KLOW | `(Less($open, $close)-$low)/$open` |
| KLOW2 | `(Less($open, $close)-$low)/($high-$low+1e-12)` |
| KSFT | `(2*$close-$high-$low)/$open` |
| KSFT2 | `(2*$close-$high-$low)/($high-$low+1e-12)` |

**Price features (4):** `OPEN0=$open/$close`, `HIGH0=$high/$close`, `LOW0=$low/$close`, `VWAP0=$vwap/$close`.

**Rolling features (29 groups × windows d ∈ {5, 10, 20, 30, 60}).** The name is the group name followed by d, e.g. `ROC5`.

| Group | Expression with window d |
|---|---|
| ROC | `Ref($close, d)/$close` (past/current; the inverse of the usual ROC) |
| MA | `Mean($close, d)/$close` |
| STD | `Std($close, d)/$close` |
| BETA | `Slope($close, d)/$close` |
| RSQR | `Rsquare($close, d)` |
| RESI | `Resi($close, d)/$close` |
| MAX | `Max($high, d)/$close` |
| MIN | `Min($low, d)/$close` (the config key is **`LOW`**; exclude it with `"LOW"`) |
| QTLU | `Quantile($close, d, 0.8)/$close` |
| QTLD | `Quantile($close, d, 0.2)/$close` |
| RANK | `Rank($close, d)` |
| RSV | `($close-Min($low, d))/(Max($high, d)-Min($low, d)+1e-12)` |
| IMAX | `IdxMax($high, d)/d` |
| IMIN | `IdxMin($low, d)/d` |
| IMXD | `(IdxMax($high, d)-IdxMin($low, d))/d` |
| CORR | `Corr($close, Log($volume+1), d)` |
| CORD | `Corr($close/Ref($close,1), Log($volume/Ref($volume, 1)+1), d)` |
| CNTP | `Mean($close>Ref($close, 1), d)` |
| CNTN | `Mean($close<Ref($close, 1), d)` |
| CNTD | `Mean($close>Ref($close, 1), d)-Mean($close<Ref($close, 1), d)` |
| SUMP | `Sum(Greater($close-Ref($close, 1), 0), d)/(Sum(Abs($close-Ref($close, 1)), d)+1e-12)` |
| SUMN | `Sum(Greater(Ref($close, 1)-$close, 0), d)/(Sum(Abs($close-Ref($close, 1)), d)+1e-12)` |
| SUMD | `(Sum(Greater($close-Ref($close, 1), 0), d)-Sum(Greater(Ref($close, 1)-$close, 0), d))/(Sum(Abs($close-Ref($close, 1)), d)+1e-12)` |
| VMA | `Mean($volume, d)/($volume+1e-12)` |
| VSTD | `Std($volume, d)/($volume+1e-12)` |
| WVMA | `Std(Abs($close/Ref($close, 1)-1)*$volume, d)/(Mean(Abs($close/Ref($close, 1)-1)*$volume, d)+1e-12)` |
| VSUMP | `Sum(Greater($volume-Ref($volume, 1), 0), d)/(Sum(Abs($volume-Ref($volume, 1)), d)+1e-12)` |
| VSUMN | `Sum(Greater(Ref($volume, 1)-$volume, 0), d)/(Sum(Abs($volume-Ref($volume, 1)), d)+1e-12)` |
| VSUMD | `(Sum(Greater($volume-Ref($volume, 1), 0), d)-Sum(Greater(Ref($volume, 1)-$volume, 0), d))/(Sum(Abs($volume-Ref($volume, 1)), d)+1e-12)` |

- `Alpha158DL` also supports optional `volume` (`VOLUMEk=Ref($volume,k)/($volume+1e-12)`) and multi-window `price` blocks, but the handler does not enable them.
- **The "selected 20 features"** used by the GRU, LSTM, ALSTM, GATs, TCN, Transformer and Localformer Alpha158 configs come from `FilterCol` (`examples/benchmarks/GRU/workflow_config_gru_Alpha158.yaml:13-19`): RESI5, WVMA5, RSQR5, KLEN, RSQR10, CORR5, CORD5, CORR10, ROC60, RESI10, VSTD5, RSQR60, CORR60, WVMA60, STD5, RSQR20, CORD60, CORD10, CORR20, KLOW.
- These are chosen by LightGBM feature importance (benchmarks README). The same list is RD-Agent's `ALPHA20` (`rdagent/utils/qlib.py:4-25`).

### 2.2 Alpha360 (`loader.py:Alpha360DL`)

- Six series over 60 lags, each normalised by today's close (prices) or today's volume.
- `CLOSEi = Ref($close,i)/$close`, `OPENi = Ref($open,i)/$close`, `HIGHi = Ref($high,i)/$close`, `LOWi = Ref($low,i)/$close`, `VWAPi = Ref($vwap,i)/$close`, `VOLUMEi = Ref($volume,i)/($volume+1e-12)`.
- i runs 59…1 then 0. The `*0` terms are `$x/$close`, so `CLOSE0 = 1` and `VOLUME0 ≈ 1`.
- 6 × 60 = 360. This is raw price data meant for sequence models (`d_feat=6`).

### 2.3 Label and processors (`handler.py`)

**Label:** `["Ref($close, -2)/Ref($close, -1) - 1"], ["LABEL0"]` for both handlers. The `*vwap` variants use `$vwap`.
- Rationale (`docs/component/data.rst:488`): after seeing the close on day T you can buy on T+1 and sell on T+2, which matches China's T+1 rule.
- `MultiHorizonGenBase` documents this as `label_leak_n=2` (`qlib/workflow/task/gen.py:307-323`).

**Default processors:**
- `_DEFAULT_LEARN_PROCESSORS = [DropnaLabel, CSZScoreNorm(fields_group="label")]`.
- `_DEFAULT_INFER_PROCESSORS = [ProcessInf, ZScoreNorm, Fillna]`. **Alpha360 uses these; Alpha158 uses `infer_processors=[]`.** Trees don't need scaling, and benchmark configs override them for neural networks.
- `check_transform_proc` injects `fit_start_time` and `fit_end_time` into any processor that accepts them (`handler.py:12-34`).

**Processor semantics** (`qlib/data/dataset/processor.py`):

| Processor | What it does |
|---|---|
| `DropnaLabel` | Drops rows with a NaN label. `is_for_infer=False`. |
| `DropnaProcessor` | Drops rows with any NaN. |
| `DropCol`, `FilterCol` | Remove or keep columns. |
| `ProcessInf` | Replaces ±inf with that column's cross-sectional mean for the day (the source comments "FIXME: Such behavior is very weird"). |
| `Fillna(fill_value=0)` | Fills NaN with 0. |
| `CSZFillna` | Fills NaN with the cross-sectional mean. |
| `MinMaxNorm`, `ZScoreNorm` | Fit on `[fit_start_time, fit_end_time]` only. Source note: "`fit_end_time` **must not** include any information from the test data". |
| `RobustZScoreNorm` | Median and MAD×1.4826, fit on the fit window, `clip_outlier` to ±3. |
| `CSZScoreNorm` | Per-date z-score, or robust. |
| `CSRankNorm` | Per-date `(rank_pct - 0.5)*3.46`, giving roughly unit std. |
| `TanhProcess`, `HashStockFormat` | Other utilities. |
| `TimeRangeFlt` | Explicitly marked "WARNING: It may induce leakage!!!" (`processor.py:383-387`). |

**Why labels are normalised cross-sectionally:** the model learns the *relative* ranking within each day, which removes market beta and day-level drift. The neural-network configs use `CSRankNorm` on the label, which is robust to fat tails.

---

## 3. Models and benchmark results

### 3.1 Models and hyperparameters

Hyperparameters are from `examples/benchmarks/*/workflow_config_*.yaml`, extracted from the YAML itself.

| Model (class, file) | Family | Dataset / processors | Key hyperparameters |
|---|---|---|---|
| `LinearModel` (`linear.py`) | Linear: ols/nnls/ridge/lasso | Alpha158; RobustZScoreNorm+Fillna / DropnaLabel+CSRankNorm | `estimator: ols` |
| `LGBModel` (`gbdt.py`) | GBDT (LightGBM) | Alpha158 defaults. Alpha360: `infer=[]`, learn=CSRankNorm | `loss mse, colsample_bytree 0.8879, learning_rate 0.2 (Alpha360: 0.0421), subsample 0.8789, lambda_l1 205.6999, lambda_l2 580.9768, max_depth 8, num_leaves 210`; `early_stopping_rounds 50, num_boost_round 1000` (class defaults) |
| `XGBModel` (`xgboost.py`) | GBDT | Alpha158 / Alpha360 | `eta 0.0421, max_depth 8, n_estimators 647, subsample 0.8789, colsample_bytree 0.8879` |
| `CatBoostModel` (`catboost_model.py`) | GBDT | Alpha158 / Alpha360 | `RMSE, lr 0.0421, max_depth 6, num_leaves 100, grow_policy Lossguide, bootstrap Poisson, subsample 0.8789` |
| `DEnsembleModel` (`double_ensemble.py`) | Ensemble of LightGBM with sample re-weighting and feature selection | Alpha158 / Alpha360 | `num_models 3, enable_sr/fs true, bins_sr 10, bins_fs 5, decay 0.5, sample_ratios [0.8..0.4], epochs 28 (Alpha360: 136)`, plus the LightGBM parameters |
| `HFLGBModel` (`highfreq_gdbt_model.py`) | LightGBM, binary, high-frequency | Alpha158 at 1min | `objective binary, lr 0.01, max_depth 8, num_leaves 150, l1 1.5, l2 1` |
| `DNNModelPytorch` (`pytorch_nn.py`) | MLP | Alpha158: DropCol VWAP0 + CSZFillna / CSZScoreNorm | `lr 0.002, max_steps 8000, batch 8192, wd 2e-4, input_dim 157` |
| `GeneralPTNN` (`pytorch_general_nn.py`) | Wrapper for any `nn.Module` | Configurable | `pt_model_uri`, `pt_model_kwargs` (used by RD-Agent) |
| `LSTM` (`pytorch_lstm[_ts].py`) | RNN | Alpha360 d_feat 6; Alpha158-20 via TSDatasetH, step_len 20 | `hidden 64, layers 2, lr 1e-3, batch 800, early_stop 20/10` |
| `GRU` (`pytorch_gru[_ts].py`) | RNN | Same | `hidden 64, layers 2, lr 1e-3 (Alpha158-ts: 2e-4)` |
| `ALSTM` (`pytorch_alstm[_ts].py`) | Attention RNN | Same | `rnn_type GRU, hidden 64, layers 2, lr 1e-3` |
| `TCN` (`pytorch_tcn[_ts].py`) | Temporal CNN | Same | Alpha360: `n_chans 128, k 3`; Alpha158: `n_chans 32, k 7`; `layers 5, dropout 0.5` |
| `TransformerModel`, `LocalformerModel` | Transformer | Same | `seed 0` (class defaults otherwise) |
| `GATs` (`pytorch_gats[_ts].py`) | Graph attention across stocks | Same | `dropout 0.7, lr 1e-4`, base LSTM pretrained from `benchmarks/LSTM/*.pkl` |
| `HIST` (`pytorch_hist.py`) | Graph with stock-to-concept mapping | Alpha360 | `metric ic, lr 1e-4`, needs `stock2concept.npy` + `stock_index.json` (China-specific) |
| `IGMTF` (`pytorch_igmtf.py`) | Instance-graph, multi-timescale | Alpha360 | `lr 1e-4, metric ic`, base LSTM |
| `SFM` (`pytorch_sfm.py`) | State-frequency-memory RNN | Alpha360 | `hidden 64, freq_dim 25, output_dim 32, lr 1e-3` |
| `TabnetModel` (`pytorch_tabnet.py`) | TabNet | Alpha158 / Alpha360 | `pretrain true, seed 993` |
| `TRAModel` (`pytorch_tra.py`) | Temporal Routing Adaptor (router + several predictors) | MTSDatasetH | `num_states 3, LSTM hidden 64, lr 1e-3, lamb 1.0, rho 0.99, transport_method router` |
| `TCTS` (`pytorch_tcts.py`) | GRU plus learned scheduling of auxiliary tasks | Alpha360 | `fore_lr 2e-3, weight_lr 2e-3, output_dim 3, steps 3` |
| `ADARNN` (`pytorch_adarnn.py`) | Distribution-shift-adaptive RNN | Alpha360 | `hidden 64, lr 1e-3, batch 800` |
| `ADD` (`pytorch_add.py`) | Adversarial decomposition (GRU, gradient reversal) | Alpha360 | `gamma 0.1, gamma_clip 0.2, mu 0.2, metric ic, batch 5000` |
| `KRNN` (`pytorch_krnn.py`) | CNN + K parallel RNNs | Alpha360 | `cnn_dim 8, rnn_dim 8, rnn_dups 2` |
| `Sandwich` (`pytorch_sandwich.py`) | CNN–KRNN–CNN | Alpha360 | `cnn_dim_1/2 16, rnn_dim 8` |
| TFT (`examples/benchmarks/TFT/tft.py`) | Temporal Fusion Transformer (own code) | Alpha158-20 | — |

Model families are inferred from class names and paper titles. The architecture internals were not read line by line.

### 3.2 Reported results on CSI300

Source: `examples/benchmarks/README.md`. Values are the mean ± std over 20 seeds. The benchmark backtest uses TopkDropout `topk=50`, `n_drop=5`, `open_cost=0.0005`, `close_cost=0.0015`, `min_cost=5`, `limit_threshold=0.095`, `deal_price=close`, test period 2017-01-01 to 2020-08-01.

**Alpha158:**

| Model | IC | ICIR | Rank IC | Rank ICIR | Ann. Ret | IR | MDD |
|---|---|---|---|---|---|---|---|
| TCN | 0.0279 | 0.2181 | 0.0421 | 0.3429 | 0.0262 | 0.4133 | -0.1090 |
| TabNet | 0.0204 | 0.1554 | 0.0333 | 0.2552 | 0.0227 | 0.3676 | -0.1089 |
| Transformer | 0.0264 | 0.2053 | 0.0407 | 0.3273 | 0.0273 | 0.3970 | -0.1101 |
| GRU (20 feat) | 0.0315 | 0.2450 | 0.0428 | 0.3440 | 0.0344 | 0.5160 | -0.1017 |
| LSTM (20 feat) | 0.0318 | 0.2367 | 0.0435 | 0.3389 | 0.0381 | 0.5561 | -0.1207 |
| Localformer | 0.0356 | 0.2756 | 0.0468 | 0.3784 | 0.0438 | 0.6600 | -0.0952 |
| SFM | 0.0379 | 0.2959 | 0.0464 | 0.3825 | 0.0465 | 0.5672 | -0.1282 |
| ALSTM (20 feat) | 0.0362 | 0.2789 | 0.0463 | 0.3661 | 0.0470 | 0.6992 | -0.1072 |
| GATs (20 feat) | 0.0349 | 0.2511 | 0.0462 | 0.3564 | 0.0497 | 0.7338 | -0.0777 |
| TRA (20 feat) | 0.0404 | 0.3197 | 0.0490 | 0.4047 | 0.0649 | 1.0091 | -0.0860 |
| Linear | 0.0397 | 0.3000 | 0.0472 | 0.3531 | 0.0692 | 0.9209 | -0.1509 |
| TRA | 0.0440 | 0.3535 | 0.0540 | 0.4451 | 0.0718 | 1.0835 | -0.0760 |
| CatBoost | 0.0481 | 0.3366 | 0.0454 | 0.3311 | 0.0765 | 0.8032 | -0.1092 |
| XGBoost | 0.0498 | 0.3779 | 0.0505 | 0.4131 | 0.0780 | 0.9070 | -0.1168 |
| TFT (20 feat) | 0.0358 | 0.2160 | 0.0116 | 0.0720 | 0.0847 | 0.8131 | -0.1824 |
| MLP | 0.0376 | 0.2846 | 0.0429 | 0.3220 | 0.0895 | 1.1408 | -0.1103 |
| LightGBM | 0.0448 | 0.3660 | 0.0469 | 0.3877 | 0.0901 | 1.0164 | -0.1038 |
| DoubleEnsemble | 0.0521 | 0.4223 | 0.0502 | 0.4117 | 0.1158 | 1.3432 | -0.0920 |

**Alpha360:**

| Model | IC | ICIR | Rank IC | Rank ICIR | Ann. Ret | IR | MDD |
|---|---|---|---|---|---|---|---|
| Transformer | 0.0114 | 0.0716 | 0.0327 | 0.2248 | -0.0270 | -0.3378 | -0.1653 |
| TabNet | 0.0099 | 0.0593 | 0.0290 | 0.1887 | -0.0369 | -0.3892 | -0.2145 |
| MLP | 0.0273 | 0.1870 | 0.0396 | 0.2910 | 0.0029 | 0.0274 | -0.1385 |
| Localformer | 0.0404 | 0.2932 | 0.0542 | 0.4110 | 0.0246 | 0.3211 | -0.1095 |
| CatBoost | 0.0378 | 0.2714 | 0.0467 | 0.3659 | 0.0292 | 0.3781 | -0.0862 |
| XGBoost | 0.0394 | 0.2909 | 0.0448 | 0.3679 | 0.0344 | 0.4527 | -0.1004 |
| DoubleEnsemble | 0.0390 | 0.2946 | 0.0486 | 0.3836 | 0.0462 | 0.6151 | -0.0915 |
| LightGBM | 0.0400 | 0.3037 | 0.0499 | 0.4042 | 0.0558 | 0.7632 | -0.0659 |
| TCN | 0.0441 | 0.3301 | 0.0519 | 0.4130 | 0.0604 | 0.8295 | -0.1018 |
| ALSTM | 0.0497 | 0.3829 | 0.0599 | 0.4736 | 0.0626 | 0.8651 | -0.0994 |
| LSTM | 0.0448 | 0.3474 | 0.0549 | 0.4366 | 0.0647 | 0.8963 | -0.0875 |
| ADD | 0.0430 | 0.3188 | 0.0559 | 0.4301 | 0.0667 | 0.8992 | -0.0855 |
| GRU | 0.0493 | 0.3772 | 0.0584 | 0.4638 | 0.0720 | 0.9730 | -0.0821 |
| AdaRNN | 0.0464 | 0.3619 | 0.0539 | 0.4287 | 0.0753 | 1.0200 | -0.0936 |
| GATs | 0.0476 | 0.3508 | 0.0598 | 0.4604 | 0.0824 | 1.1079 | -0.0894 |
| TCTS | 0.0508 | 0.3931 | 0.0599 | 0.4756 | 0.0893 | 1.2256 | -0.0857 |
| TRA | 0.0485 | 0.3787 | 0.0587 | 0.4756 | 0.0920 | 1.2789 | -0.0834 |
| IGMTF | 0.0480 | 0.3589 | 0.0606 | 0.4773 | 0.0946 | 1.3509 | -0.0716 |
| HIST | 0.0522 | 0.3530 | 0.0667 | 0.4576 | 0.0987 | 1.3726 | -0.0681 |
| KRNN | 0.0173 | 0.1210 | 0.0270 | 0.2018 | -0.0465 | -0.5415 | -0.2919 |
| Sandwich | 0.0258 | 0.1924 | 0.0337 | 0.2624 | 0.0005 | 0.0001 | -0.1752 |

- The README also has CSI500 tables. Notably LightGBM on Alpha158 reaches IR 1.565.
- The DoubleEnsemble and Linear CSI500 rows contain identical numbers (`0.0382 / 0.1723 / -0.4876`), which looks like a copy-paste error in the README.
- **Takeaway:** on hand-crafted Alpha158, plain LightGBM/DoubleEnsemble is as good as or better than deep models, and is much cheaper. Start AlgoSharp with LightGBM.

---

## 4. Strategies and the exchange model

### 4.1 `TopkDropoutStrategy` (`qlib/contrib/strategy/signal_strategy.py:74-295`)

**Parameters:** `topk`, `n_drop`, `method_sell="bottom"|"random"`, `method_buy="top"|"random"`, `hold_thresh=1` (minimum holding bars), `only_tradable=False`, `forbid_all_trade_at_limit=True`. From `BaseSignalStrategy`: `risk_degree=0.95` (fraction of total value invested) and `signal` (`(model,dataset)`, a Series/DataFrame, or `<PRED>`).

**Algorithm on each step:**
1. `pred_score` is the signal for the **previous** step (`get_step_time(trade_step, shift=1)`). Only the first column is used.
2. `last` is the current holdings, sorted by score.
3. `today` is the best-scored names **not** held, up to `n_drop + topk - len(last)`.
4. `comb = last ∪ today`, sorted by score. `sell` is the held names that fall in the bottom `n_drop` of `comb`. This prevents selling a high-score name to buy a lower-score one.
5. `buy = today[: len(sell) + topk - len(last)]`.
6. Sells are executed first on a copied position to free cash. A sell is skipped if the stock is not tradable, or if it has been held fewer than `hold_thresh` bars.
7. Cash is split equally: `value = cash*risk_degree/len(buy)`, then `amount = value/deal_price`, rounded to `trade_unit` using `factor`.

So at most `n_drop` names rotate per step, which caps turnover at about `n_drop/topk` per day. The source TODO notes that `forbid_all_trade_at_limit=True` is stricter than reality.

**Note:** RD-Agent's docs say TopkDropout "randomly drops 5" (`docs/scens/quant_agent_fin.rst`). The code default is `method_sell="bottom"`, so the docs are wrong.

### 4.2 Other strategies

- `WeightStrategyBase` produces target weights through `OrderGenWOInteract` or `OrderGenWInteract` (`order_generator.py`).
- `EnhancedIndexingStrategy` needs risk-model files (`factor_exp`, `factor_cov`, `specific_risk`, optional `blacklist`) and an optimiser (`qlib/contrib/strategy/optimizer`).
- `SoftTopkStrategy` (`cost_control.py`) does budget-constrained rebalancing with `trade_impact_limit`.
- Rule-based execution strategies (`rule_strategy.py`):
  - `TWAPStrategy` and `SBBStrategyBase`/`SBBStrategyEMA` (split orders across sub-bars).
  - `ACStrategy` (Almgren–Chriss).
  - `RandomOrderStrategy`, `FileOrderStrategy`.

### 4.3 Exchange (`qlib/backtest/exchange.py`)

- **Defaults** (`:51-63`): `open_cost=0.0015`, `close_cost=0.0025`, `min_cost=5.0`, `impact_cost=0.0`. `trade_unit`, `limit_threshold` and `deal_price` come from the region config if not given. CN is `100 / 0.095 / close`; US is `1 / None / close`; TW is `1000 / 0.1 / close`.
- **`deal_price`:** a string like `"close"` or `"$vwap"`, or a `(buy_price, sell_price)` tuple.
- **`limit_threshold`:**
  - `None`: only suspension blocks trading.
  - A float: `limit_buy = $change >= th`, `limit_sell = $change <= -th`.
  - A `(buy_expr, sell_expr)` tuple of expressions that are True when blocked.
  - A NaN `$close` always means suspended (`_update_limit`, `:283-297`).
- **`volume_threshold`:** `("cum"|"current", expr)` per `all`/`buy`/`sell`, e.g. `("cum","0.2*DayCumsum($volume,'9:45','14:45')")`.
- **Cost per order** (`_calc_trade_info_by_order`, `:859-952`):
  - `adj = impact_cost*(trade_val/total_day_trade_val)^2`.
  - `cost_ratio = close_cost+adj` for a sell, `open_cost+adj` for a buy.
  - `trade_cost = max(trade_val*cost_ratio, min_cost)`, and 0 if nothing traded.
  - Buys are clipped to cash; sells are clipped to the position and rounded to the trade unit unless the whole position is sold.
  - The docstring suggests `impact_cost≈0.1`.
- **Adjusted-price mode:** if `$factor` is NaN where `$close` exists, the exchange warns, trades in adjusted prices, and **disables `trade_unit`** (`:225-236`).

---

## 5. Evaluation

- **IC and Rank IC** (`qlib/contrib/eva/alpha.py:160-183`): for each datetime, Pearson (`ic`) and Spearman (`ric`) correlation between the prediction and the **raw** label.
  - `SigAnaRecord` reports `IC=mean(ic)`, `ICIR=mean/std`, `Rank IC`, `Rank ICIR` (`record_temp.py:317-345`).
- **Long-short** (`calc_long_short_return`, `alpha.py:71-113`): per day, the mean label of the top 20% minus the bottom 20%, divided by 2, plus the long-minus-average return. It is annualised with `ann_scaler` (default 252) in `SigAnaRecord`.
- **Portfolio risk** (`qlib/contrib/evaluate.py:26-93`, `risk_analysis(r, N, freq, mode)`):
  - `mode="sum"` (the default): `annualized_return = mean*N`, `information_ratio = mean/std*sqrt(N)`, `max_drawdown = min(cumsum - cummax(cumsum))`.
  - The docstring says this is by design: returns are summed, not compounded.
  - `mode="product"` gives geometric CAGR and percentage drawdown.
  - Scaler from `freq`: day 238, week 50, month 12, minute 240×238.
- **`PortAnaRecord`** analyses `return - bench` (excess, without cost) and `return - bench - cost` (excess, with cost) (`record_temp.py:514-519`). It also reports `indicator_analysis` for execution quality: `ffr` (fill rate), `pa` (price advantage), `pos` (positive rate) (`evaluate.py:96-136`).

---

## 6. Online serving and rolling retraining

**`RollingGen`** (`qlib/workflow/task/gen.py:142-182`):
- `step` (default 40 trading days).
- `rtype`: `ROLL_EX` (fixed start, expanding window) or `ROLL_SD` (sliding fixed-size window).
- `ds_extra_mod_func=handler_mod`, which extends the handler's `end_time` to cover the new test segment.
- **`trunc_days`**: "trunc some data to avoid future information leakage". `trunc_segments` cuts train and valid to end `days` trading days before the test start (`gen.py:128-139`).
- `TimeAdjuster.truncate` says that for the label `Ref($close,-2)/Ref($close,-1)-1`, days should be **2+1=3** (`qlib/workflow/task/utils.py:203-233`).

**`qlib/contrib/rolling/base.py`:** `Rolling(horizon=20, step=20)` overrides the label to `Ref($close, -{h+1})/Ref($close,-1)-1` and builds `RollingGen(step, trunc_days=horizon+1)` (`:57-58, 154-199`).

**Online stack:**
- `OnlineManager` (`qlib/workflow/online/manager.py`) runs strategies through `first_train` and then `routine`: update online predictions → prepare tasks → train → `prepare_online_models` → `prepare_signals`.
- It supports real online use or historical simulation, with `Trainer` vs `DelayTrainer` (docstring table at the top of the file).
- `RollingStrategy` (`online/strategy.py:~95-210`) always promotes the latest rolling model and generates following tasks with `rg.gen_following_tasks(task, calendar_latest)`.
- `PredUpdater`/`DSBasedUpdater` (`online/update.py:87-190`) extend `pred.pkl` up to `to_date` using `hist_ref` (≈ step_len−1) of lookback.
- `TrainerRM` and `DelayTrainerRM` need MongoDB (`config.py`, the `mongo` section). `TrainerR` does not.
- Example: `examples/online_srv/rolling_online_management.py`.

**Concept drift:**
- **Baseline:** periodic rolling retrain ("RR").
- **DDG-DA** (`examples/benchmarks_dynamic/DDG-DA`, `qlib/contrib/rolling/ddgda.py`, `qlib/contrib/meta/data_selection`): learns to predict the next period's data distribution and re-weights or generates training samples.
- Reported (`examples/benchmarks_dynamic/README.md`) with a 20-day horizon and 20-day roll: RR[LightGBM] IC 0.0816 / Ann. 0.0771 / IR 1.32, versus DDG-DA[LightGBM] IC 0.0878 / Ann. 0.1261 / IR 2.01.
- The same README warns that Yahoo data lacks VWAP, so the VWAP features are 0, which makes the matrix rank-deficient and breaks DDG-DA.

---

## 7. High-frequency and intraday support

- **1-minute data exists for China:** `get_data.py qlib_data --interval 1min --region cn`. `HIGH_FREQ_CONFIG` is at `qlib/config.py:~308`. `min_data_shift` shifts the session minutes.
- **`examples/highfreq/workflow_config_High_Freq_Tree_Alpha158.yaml`:** Alpha158 at `freq: '1min'` with RobustZScoreNorm (no clipping) + Fillna and DropnaLabel + CSRankNorm. The label `Ref($close,-2)/Ref($close,-1)-1` here means minute to minute. The model is `HFLGBModel` binary. It reports IC 0.0349 and long precision 0.511 (`examples/highfreq/README.md`).
- **High-frequency handlers** (`qlib/contrib/data/highfreq_handler.py`): `HighFreqHandler` and `HighFreqGeneralHandler(day_length=240)` normalise prices by the previous day's last close using `DayLast(Ref(x, 240))` and filter paused bars. **240 is the CN minute count; NSE has 375.**
- **Nested execution** (day → 30min → 5min → 1min) in `examples/nested_decision_execution` uses separate `provider_uri` entries for day and 1min.
- **What NSE intraday needs:**
  1. Patch or fork `qlib/utils/time.py` to add an IN session (09:15–15:30) to `get_min_cal`, `is_single_value` (last bar 15:29) and `time_to_day_index`.
  2. Add `REG_IN` to `qlib/constant.py` and `_default_region_config`.
  3. Fix `risk_analysis` scalers (375 minutes per day).
  4. Set `day_length=375` in `HighFreqGeneralHandler`.
  5. Or avoid resampling and minute backtests entirely, and use Qlib only for intraday feature computation, training and IC evaluation at a stored frequency such as `5min`.
- Whether IC-only workflows run cleanly at an NSE minute frequency without the patch is UNVERIFIED; it needs a test.

---

## 8. RD-Agent and quant (RD-Agent(Q))

1. **What it does.** An LLM-driven research and development loop that alternates **factor** experiments and **model** experiments on Qlib, keeping a best-so-far ("SOTA") library of each. The claim is "~2× higher ARR than benchmark factor libraries while using over 70% fewer factors, at a cost under $10" (README; NeurIPS 2025, arXiv 2505.15155; claim not verified).
2. **Entry point.** `rdagent fin_quant` maps to `rdagent/app/qlib_rd_loop/quant.py:QuantRDLoop`. Its steps are `direct_exp_gen` (propose) → `coding` → `running` → `feedback`. There are also `fin_factor`, `fin_model` and `fin_factor_report` (factors extracted from PDF research reports).
3. **Choosing factor vs model.** `QUANT_PROP_SETTING.action_selection` is `"bandit"` (default), `"llm"` or `"random"` (`app/qlib_rd_loop/conf.py:151`; `scenarios/qlib/proposal/quant_proposal.py`).
   - The bandit is `LinearThompsonTwoArm` over an 8-dim metric vector [IC, ICIR, RankIC, RankICIR, ARR, IR, −MDD, ARR/−MDD].
   - Reward weights are `(0.1,0.1,0.05,0.05,0.25,0.15,0.1,0.2)` (`proposal/bandit.py`).
4. **Bug found.** `extract_metrics_from_experiment` reads `"1day.excess_return_with_cost.annualized_return "` **with a trailing space** (`bandit.py:44`). ARR therefore always defaults to 0.0, as does the derived Sharpe term. Those two terms hold 0.45 of the reward weight.
5. **What the LLM does:**
   - Generates hypotheses with reasons and observations, using a context of past hypotheses and feedback plus the SOTA experiment.
   - Turns a hypothesis into tasks.
   - **Writes factor code:** a Python file that reads `daily_pv.h5` (adjusted OHLCV + factor from Qlib, built by `scenarios/qlib/experiment/factor_data_template/generate.py`) and writes `result.h5`.
   - **Writes model code:** a PyTorch `nn.Module` in `model.py`, run through `GeneralPTNN` with `pt_model_uri: "model.model_cls"` in `model_template/conf_sota_factors_model.yaml`.
   - Writes feedback, and **decides "Replace Best Result"** by comparing IC, ARR-with-cost and MDD against SOTA (`developer/feedback.py:17-21, 110`).
   - Code is iterated by CoSTEER using execution feedback and a knowledge base. Factor checks in `components/coder/factor_coder/eva_utils.py` include output format, daily datetime index, row count, missing values, equal-value ratio, correlation with ground truth, and value checks.
6. **How it plugs into Qlib** (`developer/factor_runner.py`):
   - New factors are de-duplicated against the SOTA library. A new factor is dropped if its maximum mean daily correlation with any SOTA factor is ≥ 0.99.
   - The result is written to `combined_factors_df.parquet` and run with `qrun conf_combined_factors.yaml`.
   - That config uses a `NestedDataLoader` of Alpha158DL (base features, i.e. ALPHA20) + `StaticDataLoader(parquet)`, LightGBM with the benchmark parameters, and TopkDropout 50/5 with CN costs.
   - If a SOTA model exists, it uses `conf_combined_factors_sota_model.yaml`: TSDatasetH, `step_len 20`.
   - Qlib runs inside Docker image `local_qlib:latest`, built from `scenarios/qlib/docker/Dockerfile`: `pytorch/pytorch:2.2.1-cuda12.1`, Qlib pinned to commit `2fb9380b…`, with `~/.qlib` mounted at `/root/.qlib` (`rdagent/utils/env.py:~1049-1060`). A Conda option exists.
   - Segments and dates come from env vars (`QLIB_FACTOR_*`/`QLIB_QUANT_*`; defaults: train 2008–2014, valid 2015–2016, test 2017-01-01 to 2020-08-01).
7. **Requirements:** Linux only; Docker runnable without sudo; Python ≥ 3.10 (`pyproject.toml`; 3.10/3.11 tested); an LLM API through LiteLLM (`CHAT_MODEL`, `EMBEDDING_MODEL`, `OPENAI_API_KEY`/`OPENAI_API_BASE`); a GPU is optional; the factor execution timeout is 3600 s (`factor_coder/config.py:22`).
8. **For AlgoSharp:**
   - Using it would mean replacing `cn_data`/`csi300`/`SH000300`/costs in the four template YAMLs plus `generate.py`, and rewriting the China-specific prompt context (`scenarios/qlib/experiment/prompts.yaml:164, 259` mentions CSI300).
   - It sends market context to an LLM provider and runs LLM-written code inside Docker.
   - Treat it as a phase-3 experiment, after a working Qlib pipeline exists.

---

## 9. Pitfalls Qlib guards against, with code

| Pitfall | Guard in Qlib | Where |
|---|---|---|
| Label look-ahead / execution realism | Label is T+1→T+2. The strategy uses the prediction from step T-1 to trade at step T. | `handler.py:96,155`; `signal_strategy.py` (`shift=1`); `docs/component/data.rst:488` |
| Using future rows in training near the test boundary | `trunc_days` / `trunc_segments`; `label_leak_n=2`; `Rolling` uses `trunc_days=horizon+1` | `task/gen.py:128-139, 307-349`; `task/utils.py:203-233`; `contrib/rolling/base.py:198-199` |
| Normalisation statistics leaking from test | `fit_start_time`/`fit_end_time` required; "must not include any information from the test data" | `processor.py:197-290`; `handler.py:12-34` |
| Training on rows whose label is unknown | `DropnaLabel` in learn only (`is_for_infer=False`) | `processor.py:105-111` |
| IC measured on a transformed label | `SignalRecord` saves the `DK_R` raw label | `record_temp.py:179-195` |
| Survivorship / changing index membership | Instruments are date spans per symbol; `list_instruments` intersects the spans | `data/data.py:693-716`; `dump_bin.py:save_instruments` |
| Leaky stock filter | `TimeRangeFlt` flagged "It may induce leakage!!!" | `processor.py:383-387` |
| Trading suspended or limit-locked names | NaN `$close` means suspended; limit flags; `forbid_all_trade_at_limit` | `exchange.py:283-297`; `signal_strategy.py` |
| Bad backtest end bar | End time shifted back one step because the right bar boundary needs one extra calendar step | `record_temp.py:480-491` |
| Fundamentals look-ahead | Point-in-time provider (`P`, `PRef`, `LocalPITProvider`) | `qlib/data/pit.py`; `ops.py:1682`; `scripts/dump_pit.py` |
| Over-normalising the validation split | Default segments: train 2008–14, valid 2015–16, test 2017–20, fit window = train | `examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml` |
| Unsafe pickles | `load_object(trusted=...)` | `workflow/recorder.py:96, 423`; `qlib/utils/pickle_utils.py` |

Caveat: `Rolling` operators use `min_periods=1`, so a 60-day feature on day 3 of a series is silently computed on 3 values (`ops.py:742-750`). Mask the first `max_window` bars after listing yourself, or use `filter_pipe`.

---

## 10. Adoption plan for AlgoSharp

### 10.1 What AlgoSharp has today

- **Strategy interface.** `StrategyBase` (`app/services/strategy/base.py`) is event-driven: `on_tick`, `on_candle`, `on_order_update`, `get_state`, `reset`.
- **Signal schema** (`app/schemas/strategy.py`): `action ∈ {BUY, SELL, EXIT_LONG, EXIT_SHORT, HOLD}`, `confidence ∈ [0,1]`, `quantity`, `price`, `sl_price`, `target_price`.
- **`StrategyManager`** routes ticks and candles by symbol and gates every signal through `RiskManager` before `broker.place_order`.
- **`AlgoSharpCore`** is a hand-weighted 0–100 score over:
  - Supply/demand zones (`analysis/supply_demand.py`; zones exclude the last `lookback` bars, so there is no look-ahead).
  - Patterns (`analysis/patterns.py`).
  - EMA, RSI, MACD, ATR, VWAP and Bollinger (`analysis/indicators.py`).
  - Volume and depth (`analysis/volume.py`).
  - Static VIX and USDINR (`trading_config.py`).
  - `SIGNAL_SCORE_THRESHOLD = 60`, `MIS`, capital ₹10,000, trades 09:30–13:30, square-off 15:10.
- **Observation (not a requested fix):** `indicators.vwap()` is a cumulative sum over the whole frame. On the rolling `tail(75)` 5-minute buffer and on 90 daily bars it is not anchored at the session open.
- **Data.**
  - `angel_feed.get_candles` returns `[[iso_time(IST), o, h, l, c, v], ...]`, oldest first.
  - Maximum days per request (`CANDLE_INTERVALS`, `app/services/data_ingestion/angel_feed.py:45-54`): 1m 30, 3m 60, 5m 100, 10m 100, 15m 200, 30m 200, 1h 400, 1d 2000.
  - The `ohlcv_1m` TimescaleDB table is at `app/models/market.py`.
  - `grep` found no split, bonus or dividend handling in `app/`.

### 10.2 Converting candles to Qlib format (daily first)

1. **Backfill.**
   - Use Angel `ONE_DAY` (≤ 2000 days per request) for every symbol in `STOCK_UNIVERSE` and a wider training universe (NIFTY 100/200/500, see step 4).
   - Fetch indices too, as benchmark instruments, e.g. NIFTY 50.
   - Index tokens and whether index candles carry volume are UNVERIFIED; check the Angel scrip master. Index volume is likely 0.
   - Chunk requests to the per-request limits above. How far back Angel 1-minute history goes is UNVERIFIED.
2. **Normalise times.** Parse the ISO time, convert to Asia/Kolkata, then **drop the timezone**. Day frequency uses `YYYY-MM-DD`; minute frequency uses `YYYY-MM-DD HH:MM:SS`, which is the bar start, matching Qlib's convention.
3. **Corporate-action adjustment.**
   - Angel candles are assumed to be **unadjusted**. UNVERIFIED; check one known split or bonus date.
   - Build a split/bonus/dividend table, from NSE corporate-action data, which `app/services/nse` might reach (UNVERIFIED).
   - Compute a backward-adjusted close, then `factor = adj_close/raw_close`.
   - Store `open/high/low/close × factor` and `volume / factor`. Optionally rescale so the first close is 1, as Yahoo does (`collector.py:491-511`).
   - Keep the invariants: raw price = `$close/$factor`, raw volume = `$volume*$factor`.
4. **Derived columns.**
   - `change = close/close.shift(1) - 1`, on adjusted close.
   - `vwap`: for daily bars, compute from 1-minute candles as `Σ(typical×vol)/Σvol`. If you cannot, **drop `VWAP0`**, as the MLP config does (`DropCol ["VWAP0"]`), and do not use `Alpha*vwap`.
   - Optionally `amount`.
   - Set all fields to NaN on rows with `volume <= 0`, as Qlib's Yahoo normaliser does. **Do not apply this to index rows if index volume is 0**, or the benchmark becomes NaN.
5. **Write the CSVs.** One file per symbol, e.g. `SBIN.csv` with columns `date,open,high,low,close,volume,factor,change[,vwap]`, or a parquet file with a `symbol` column.
   - Symbols with `&` or `-` (`M&M`, `BAJAJ-AUTO`) become directory names. That works on Linux, but use a consistent sanitised code (e.g. `M_M`) and map it back.
6. **Dump.** `python scripts/dump_bin.py dump_all --data_path csv/ --qlib_dir ~/.qlib/qlib_data/nse_1d --freq day --include_fields open,high,low,close,volume,factor,change,vwap`.
   - Include the NIFTY 50 file so the union calendar covers every NSE session. That mirrors Qlib's own `IN_ALL = ^NSEI` approach.
   - Then diff `calendars/day.txt` against the official NSE holiday list. Special sessions such as Muhurat trading will appear as days (UNVERIFIED in Angel data).
   - Daily updates use `dump_update`, which appends only. Any back-correction means `dump_all` again.
7. **Instruments.**
   - `all.txt` is generated.
   - Hand-write `instruments/nifty200.txt` (and so on) with **historical** membership spans, `SYMBOL\tstart\tend`, one line per span. This removes survivorship bias for the training universe.
   - Also create `instruments/algosharp.txt` for the trading watchlist.
   - Delisted names must be included for honest backtests. Whether Angel serves delisted history is UNVERIFIED; it probably does not, in which case NSE bhavcopy archives are the alternative.
8. **Region and init.** There is no `in` region, so:

   ```python
   qlib.init(provider_uri="~/.qlib/qlib_data/nse_1d", region="us")  # us: trade_unit=1, limit=None, deal_price=close
   ```

   Set `trade_unit=1`, `limit_threshold`, `deal_price` and costs explicitly in `exchange_kwargs`. The `us` defaults happen to fit NSE cash equity's lot size of 1. **Never use `cn`**: `trade_unit=100` and the 9.5% limit are wrong for NSE.
   - The benchmark string is the NIFTY 50 instrument code you dumped (e.g. `NIFTY50`).
9. **Price limits.** NSE price bands vary by stock (UNVERIFIED specifics; F&O names have dynamic bands). A single float `limit_threshold` is wrong. Either:
   - use `None` and accept optimism, or
   - dump boolean fields such as `limit_up_hit`/`limit_down_hit` from exchange band data and pass `limit_threshold=("$limit_up_hit", "$limit_down_hit")`. This is supported by `exchange.py:290-293`.
10. **Minute data (phase 2).**
    - Dump each frequency into its own `qlib_dir` with `--freq 1min` and `--freq 5min`, and use a `provider_uri` dict.
    - Patch the time utilities as in §7 before using minute backtests, resampling or `DayCumsum`.
    - Expect to maintain a small Qlib fork or monkeypatch for `REG_IN`.

### 10.3 Which Alpha158 features transfer

- **All 158 are pure OHLCV expressions,** so all can be computed. Without true VWAP, drop `VWAP0` or the whole VWAP family.
- **Daily data:** use Alpha158 as is. It is the best-documented baseline (LightGBM IC ≈ 0.045 on CSI300). Also try the ALPHA20 subset.
- **Intraday frequencies:** windows are **bars**, not days. At 5 minutes, d=60 is 5 hours and crosses the overnight gap.
  - Recompute with session-aware windows, e.g. `{6, 12, 24, 48, 75}` five-minute bars.
  - Add overnight-gap and day-anchored features with `DayLast`-style ops once the IN session patch exists.
  - `CNTP`/`CNTN` and `ROC` across the open will be contaminated by the gap.
- **Features AlgoSharp already computes that map onto Qlib:**

| AlgoSharp | Qlib expression |
|---|---|
| EMA9/EMA21 | `EMA($close,9)/$close` |
| RSI | ≈ SUMP/SUMN (RSI-like) |
| ATR% | `Mean(Greater($high-$low, Abs($high-Ref($close,1)), Abs($low-Ref($close,1))),14)/$close`, nesting `Greater` |
| Bollinger position | `($close-Mean($close,20))/Std($close,20)` |
| Volume confirmation | `$volume/Mean(Ref($volume,1),20)` |
| Beta vs NIFTY | `Cov`/`Var` with `ChangeInstrument('NIFTY50', ...)` (`ops.py:64`) |

- Supply/demand zones and depth (bid/ask quantity) are not OHLCV. Depth has no history in candles, so do not use it as a training feature unless it is recorded going forward.

### 10.4 Label design for MIS (do not copy `Ref($close,-2)/Ref($close,-1)-1`)

- AlgoSharp enters after 09:30 and exits by 15:10, so the useful daily target is the **next session's intraday return**: `Ref($close,-1)/Ref($open,-1) - 1`. Features are known at T's close; you enter at T+1's open and exit by T+1's close.
- The roll truncation (`trunc_days`) is then 1 + 1 = 2.
- This label is my design suggestion. Qlib's T+1/T+2 rationale is China-specific.
- **Evaluating it in Qlib's backtester is awkward**: it is long-only, and positions carry between steps. Use `SigAnaRecord` (IC, Rank IC, long-short with `ann_scaler≈250`, UNVERIFIED NSE day count) plus your own vectorised open→close P&L with Indian costs.
- Use `PortAnaRecord`/TopkDropout only for a CNC (delivery) variant.

### 10.5 Indian cost model (structure only; numbers UNVERIFIED)

Qlib takes `open_cost` (buy rate), `close_cost` (sell rate), `min_cost` (absolute, combined with **max**) and `impact_cost`. Components to collect, with sources:

| Component | Buy / sell side | Intraday vs delivery | Where to verify |
|---|---|---|---|
| Brokerage | Both | Different | Angel One tariff page (flat-or-percent rule) |
| STT | Intraday: sell only; delivery: both | Different rates | NSE / Income-tax notifications |
| Exchange transaction charge | Both | Same rate | NSE circular |
| SEBI turnover fee | Both | | SEBI |
| Stamp duty | Buy only | Different | State stamp act (uniform since 2020, UNVERIFIED) |
| GST | On brokerage + exchange charges + SEBI fee | | GST rate |
| DP charge | Delivery sell only, flat per scrip per day | | Depository / Angel tariff |

How to wire these in:
- `open_cost = brokerage% + txn% + sebi% + stamp% + GST×(brokerage%+txn%+sebi%)`. `close_cost` is the same without stamp duty and plus sell-side STT.
- A "min(flat, pct)" brokerage rule and the flat DP charge cannot be expressed with `max(rate×val, min_cost)`. Subclass `Exchange` and override `_calc_trade_info_by_order`'s final `trade_cost` line (`exchange.py:947-951`), or set `min_cost=0` and fold the flat fees into the rate for your typical order size.
- At ₹10,000 capital, flat per-order fees dominate. Model them exactly.
- Slippage: use `impact_cost` (formula `impact×(order_val/day_val)²`, negligible for small orders) or add a fixed basis-point amount to both rates. Better still, make `deal_price` pessimistic, e.g. next bar's open.

### 10.6 Feeding predictions into `StrategyBase`

**Offline pipeline** (a separate process or cron job, not inside the FastAPI event loop; Qlib uses multiprocessing/joblib):
1. After 15:30 IST, ingest the day's candles, `dump_update`, then run `model.predict(dataset, segment=slice(T, T))` on the `DK_I` view. The infer processors were fit on the training window. Latest rows are kept because `DropnaLabel` is learn-only.
2. Persist `model_scores(score_date=T, symbol, score, cs_rank_pct, model_id, recorder_id)` to TimescaleDB or Redis. Keep MLflow `mlruns` for lineage.
3. Retrain on a `RollingGen` schedule. For example, monthly with `ROLL_EX`, `step≈20`, `trunc_days≥2`. Promote a model only if its rolling out-of-sample IC/RankIC beats the incumbent. That is the `RollingStrategy`/`OnlineManager` pattern without needing Mongo (`TrainerR`).

**Online consumption** (in AlgoSharp):
- Add a `set_model_scores(df)` seed method to `AlgoSharpCore`, mirroring `set_daily_df`. Load scores where `score_date == previous trading day`, **never today**.
- Use the score in one of two ways:
  - **(a)** As a universe filter: only symbols in the top-k by `cs_rank_pct` are eligible.
  - **(b)** As a component in `_generate_signal`: e.g. `+k × (cs_rank_pct - 0.5)`, with the contribution logged in `reasons`.
  - Map to `Signal.confidence` only after calibrating, e.g. bucketed hit rate.
- Alternatively, write a thin `QlibRankStrategy(StrategyBase)` that emits BUY on `on_candle` at the first bar after `TRADE_START` for the top-k names and exits at `SQUARE_OFF_TIME`. Size with the existing `_beta_adjusted_qty`, and keep every order going through `StrategyManager._process_signal` → `RiskManager` → kill switch. The model must never bypass the risk gate.
- For backtest parity, replace `datetime.now()` in `AlgoSharpCore` with a clock taken from the candle or tick timestamp. Without that, Qlib-trained signals and the live strategy cannot be evaluated on the same history.

### 10.7 What not to do

- Do not run `qlib.init(region="cn")` or reuse the CN `exchange_kwargs` (0.095 limit, 100-share unit, CSI300/`SH000300`) or `HIST`'s China concept files.
- Do not keep the `Ref($close,-2)/Ref($close,-1)-1` label for MIS. Do not set `trunc_days` smaller than the label horizon + 1.
- Do not fit any normaliser (`ZScoreNorm`, `RobustZScoreNorm`, `MinMaxNorm`) with `fit_end_time` after the training end. Do not use `TimeRangeFlt` for universe selection.
- Do not train only on today's 43-name `STOCK_UNIVERSE` or on currently listed symbols. That is survivorship bias, and cross-sectional IC over ~40 names is very noisy. Train on a broad, point-in-time universe and trade the watchlist.
- Do not mix unadjusted Angel prices into Qlib features. Splits and bonuses will look like 50–80% crashes that dominate `ROC`/`MAX`/`MIN`.
- Do not insert a back-dated day into `calendars/*.txt` and then `dump_update`. The calendar indexes stored in each `.bin` file shift, so the data becomes silently misaligned.
- Do not trust `PortAnaRecord`'s annualised return or IR for NSE without recomputing with the right N (238 is hard-coded via `freq`). Do not trust minute-frequency backtests until the time utilities have an IN session.
- Do not treat a positive TopkDropout backtest as evidence for a short-capable or MIS strategy. Qlib's exchange is long-only and carries positions overnight.
- Do not let RD-Agent or LLM-generated factor code run against production data or credentials. It executes LLM-written code (Docker-isolated by default) and sends research context to an LLM API. Port the templates off `cn_data` first, and patch the `bandit.py:44` trailing-space key.
- Do not unpickle `params.pkl`/`pred.pkl` from untrusted sources (`load_object(trusted=...)` exists for this reason).
- Do not add Qlib (Cython extension, pinned scientific stack) to the `apex_terminal` runtime image. Give the research and training side its own virtual environment or container, and exchange only score tables. Version conflicts were not checked (UNVERIFIED).

### 10.8 Suggested order of work

1. **Data.** Daily Angel backfill → adjustment → CSVs → `dump_all` → `check_data_health.py`.
2. **Baseline.** Alpha158 (no VWAP) + LightGBM with the benchmark parameters, on a point-in-time NIFTY 200, with the MIS label. Look only at IC, Rank IC and ICIR from `SigAnaRecord`.
3. **Costs.** Your own open→close P&L with verified Indian costs, plus `risk_analysis(..., N=<NSE days>)`.
4. **Rolling.** `RollingGen` retraining; compare against DDG-DA later.
5. **Integration.** Score table → `AlgoSharpCore` filter/boost, kept behind the existing risk manager and kill switch. Paper-trade first.
6. **Intraday.** Qlib time-utility patch for an IN session, 5-minute dump, `HFLGBModel`.
7. **RD-Agent.** Optional, once 1–5 are stable.
