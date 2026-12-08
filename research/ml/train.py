"""
Train and evaluate the AlgoSharp baseline model (LightGBM on Alpha158) — see README.md.

What it does, following docs/research/README.md:
  * Labels: MIS  = next session open→close        close[t+1]/open[t+1] − 1   (features known at close t)
            SWING = next open → close 5 sessions on close[t+5]/open[t+1] − 1
  * Training target: per-date cross-sectional rank (Qlib CSRankNorm): learns relative order, not market drift.
  * Model: LightGBM with Qlib's published Alpha158 benchmark parameters — fixed, NOT tuned on our test data.
  * Walk-forward: for each test year Y, train on all years < Y with a purge gap of (horizon + 1)
    sessions before Y; the last 12 months of the train span (after its own purge) are used only
    for early stopping. 2026 is a sealed holdout evaluated once with a model trained through 2025.
  * Evaluation on raw (un-normalised) returns: daily IC / Rank IC; top-K long and top-K/bottom-K
    long-short portfolios with Indian costs (costs.py) + slippage; baselines with no ML.
  * Overfitting checks: PSR and Deflated Sharpe (Bailey & López de Prado) over the trials run here.

Usage:  python train.py            (writes runs/<timestamp>/ and prints the report)
"""
import json
import math
import pathlib
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy import stats

import costs
import features

HERE = pathlib.Path(__file__).parent
DATA = HERE / "data"

LGB_PARAMS = {  # Qlib examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml
    "objective": "regression", "colsample_bytree": 0.8879, "learning_rate": 0.2,
    "subsample": 0.8789, "lambda_l1": 205.6999, "lambda_l2": 580.9768,
    "max_depth": 8, "num_leaves": 210, "verbosity": -1, "seed": 42,
    "deterministic": True, "num_threads": 16,
}
NUM_BOOST, EARLY_STOP = 1000, 50

TOP_K = 10
POSITION_NOTIONAL = 100_000      # ₹1L per position for the cost model
SLIPPAGE_PER_SIDE = 0.0003       # 3 bp per side assumed for NIFTY-100 names (half-spread + impact); an assumption
SUSPECT_MOVE = 0.20              # |open→close| above this is treated as a data error and excluded
MIN_STOCKS_PER_DAY = 50
TEST_YEARS = list(range(2016, 2026))
HOLDOUT_YEAR = 2026
HORIZON = {"MIS": 1, "SWING": 5}
TRADING_DAYS = 250               # NSE sessions per year (approx.)


# ----------------------------------------------------------------------------- data

def load():
    panel = pd.read_parquet(DATA / "daily.parquet")
    panel["date"] = pd.to_datetime(panel["date"])
    # Trading calendar from the stocks themselves (Yahoo's NIFTY series starts in 2013).
    per_day = panel.groupby("date")["symbol"].nunique()
    calendar = per_day.index[per_day >= MIN_STOCKS_PER_DAY]
    panel = panel[panel["date"].isin(calendar)]
    # Put every symbol on the same calendar so shifts mean "sessions", not "rows".
    idx = pd.MultiIndex.from_product([calendar, panel["symbol"].unique()], names=["date", "symbol"])
    panel = panel.set_index(["date", "symbol"]).reindex(idx).reset_index()
    return panel, calendar


def make_labels(panel: pd.DataFrame) -> pd.DataFrame:
    g = panel.sort_values("date").groupby("symbol", sort=False)
    o1 = g["open"].shift(-1)
    c1 = g["close"].shift(-1)
    c5 = g["close"].shift(-5)
    lab = pd.DataFrame({
        "date": panel.sort_values("date")["date"].values,
        "symbol": panel.sort_values("date")["symbol"].values,
        "MIS": (c1 / o1 - 1).values,
        "SWING": (c5 / o1 - 1).values,
    })
    suspect = lab["MIS"].abs() > SUSPECT_MOVE
    lab.loc[suspect, ["MIS", "SWING"]] = np.nan
    return lab.set_index(["date", "symbol"]).sort_index(), int(suspect.sum())


def cs_rank_norm(s: pd.Series) -> pd.Series:
    return (s.groupby(level="date").rank(pct=True) - 0.5) * 3.46


# ----------------------------------------------------------------------------- model

def fit_predict(X, y_norm, dates, train_end_excl, test_mask, horizon):
    """Train on dates < train_end_excl minus purge; early-stop on the last year of that span."""
    cal = np.sort(dates.unique())
    end_pos = np.searchsorted(cal, np.datetime64(train_end_excl)) - (horizon + 1)  # purge
    train_last = cal[end_pos - 1]
    valid_start = cal[max(0, end_pos - TRADING_DAYS)]
    fit_last = cal[max(0, end_pos - TRADING_DAYS - (horizon + 1))]  # purge between fit and valid
    d = dates
    fit_m = (d <= fit_last) & y_norm.notna()
    val_m = (d >= valid_start) & (d <= train_last) & y_norm.notna()
    dtrain = lgb.Dataset(X[fit_m], y_norm[fit_m])
    dvalid = lgb.Dataset(X[val_m], y_norm[val_m], reference=dtrain)
    booster = lgb.train(LGB_PARAMS, dtrain, NUM_BOOST, valid_sets=[dvalid],
                        callbacks=[lgb.early_stopping(EARLY_STOP, verbose=False)])
    pred = pd.Series(booster.predict(X[test_mask], num_iteration=booster.best_iteration), index=X.index[test_mask])
    return pred, booster, {"fit_rows": int(fit_m.sum()), "valid_rows": int(val_m.sum()),
                           "best_iter": int(booster.best_iteration), "train_last": str(pd.Timestamp(train_last).date())}


# ----------------------------------------------------------------------------- evaluation

def daily_ic(pred: pd.Series, label: pd.Series):
    df = pd.DataFrame({"p": pred, "y": label}).dropna()
    by = df.groupby(level="date")
    ic = by.apply(lambda g: g["p"].corr(g["y"]) if len(g) > 10 else np.nan).dropna()
    ric = by.apply(lambda g: g["p"].rank().corr(g["y"].rank()) if len(g) > 10 else np.nan).dropna()
    return ic, ric


def portfolio(pred: pd.Series, label: pd.Series, horizon: int, cost_rt: float):
    """Top-K long and top-K/bottom-K long-short. Rebalanced every `horizon` sessions (no overlap)."""
    df = pd.DataFrame({"p": pred, "y": label}).dropna()
    dates = np.sort(df.index.get_level_values("date").unique())
    rebal = set(dates[::horizon])
    rows = []
    for d, g in df.groupby(level="date"):
        if d not in rebal or len(g) < 2 * TOP_K:
            continue
        g = g.sort_values("p")
        top, bot = g["y"].iloc[-TOP_K:].mean(), g["y"].iloc[:TOP_K].mean()
        rows.append({"date": d, "long_gross": top, "ls_gross": top - bot, "universe": g["y"].mean()})
    r = pd.DataFrame(rows).set_index("date")
    r["long_net"] = r["long_gross"] - cost_rt
    r["ls_net"] = r["ls_gross"] - 2 * cost_rt
    r["universe_net"] = r["universe"] - cost_rt
    return r


def perf(r: pd.Series, periods_per_year: float) -> dict:
    r = r.dropna()
    if len(r) < 5:
        return {}
    eq = (1 + r).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    sr = r.mean() / r.std() if r.std() > 0 else np.nan
    return {
        "ann_return_pct": round(((eq.iloc[-1]) ** (periods_per_year / len(r)) - 1) * 100, 2),
        "sharpe": round(sr * math.sqrt(periods_per_year), 2),
        "max_drawdown_pct": round(dd * 100, 2),
        "hit_rate_pct": round((r > 0).mean() * 100, 1),
        "mean_bp_per_period": round(r.mean() * 1e4, 2),
        "periods": int(len(r)),
    }


def psr(r: pd.Series, sr_benchmark: float = 0.0) -> float:
    """Probabilistic Sharpe ratio (per-period SR)."""
    r = r.dropna()
    sr = r.mean() / r.std()
    g3, g4 = stats.skew(r), stats.kurtosis(r, fisher=False)
    denom = math.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))
    return float(stats.norm.cdf((sr - sr_benchmark) * math.sqrt(len(r) - 1) / denom))


def deflated_sr_benchmark(trial_srs: list) -> float:
    """Expected max per-period SR of N unskilled trials (Bailey & López de Prado 2014)."""
    n = len(trial_srs)
    if n < 2:
        return 0.0
    v = float(np.var(trial_srs, ddof=1))
    em = 0.5772156649
    return math.sqrt(v) * ((1 - em) * stats.norm.ppf(1 - 1 / n) + em * stats.norm.ppf(1 - 1 / (n * math.e)))


def ic_summary(ic: pd.Series, step: int) -> dict:
    s = ic.iloc[::step]  # non-overlapping for multi-day labels
    return {"mean": round(float(s.mean()), 4), "icir": round(float(s.mean() / s.std()), 3),
            "t_stat": round(float(s.mean() / s.std() * math.sqrt(len(s))), 2), "days": int(len(s))}


# ----------------------------------------------------------------------------- main

def main():
    t0 = time.time()
    run = HERE / "runs" / time.strftime("%Y%m%d-%H%M%S")
    run.mkdir(parents=True)
    panel, calendar = load()
    print(f"data: {panel['symbol'].nunique()} symbols, {len(calendar)} sessions {calendar[0].date()} → {calendar[-1].date()}")

    X = features.build(panel[["date", "symbol", "open", "high", "low", "close", "volume"]])
    labels, n_suspect = make_labels(panel)
    X = X.reindex(labels.index)
    has_data = panel.set_index(["date", "symbol"])["close"].reindex(labels.index).notna()
    X, labels = X[has_data.values], labels[has_data.values]
    dates = X.index.get_level_values("date")
    print(f"features: {X.shape[1]} × {len(X)} rows ({time.time() - t0:.0f}s); suspect rows excluded: {n_suspect}")

    report = {"universe_symbols": int(panel["symbol"].nunique()), "sessions": len(calendar),
              "period": [str(calendar[0].date()), str(calendar[-1].date())], "features": X.shape[1],
              "suspect_rows_excluded": n_suspect, "params": LGB_PARAMS, "top_k": TOP_K,
              "slippage_per_side": SLIPPAGE_PER_SIDE, "labels": {}}
    importances = []
    trial_srs = []

    for name, h in HORIZON.items():
        y = labels[name]
        y_norm = cs_rank_norm(y)
        cost_rt = (costs.mis_round_trip(POSITION_NOTIONAL) if name == "MIS"
                   else costs.cnc_round_trip(POSITION_NOTIONAL)) + 2 * SLIPPAGE_PER_SIDE
        preds, folds = [], []
        for year in TEST_YEARS + [HOLDOUT_YEAR]:
            test_m = (dates.year == year)
            if test_m.sum() == 0:
                continue
            p, booster, info = fit_predict(X, y_norm, dates, f"{year}-01-01", test_m, h)
            info["year"] = year
            folds.append(info)
            p.name = year
            preds.append(p)
            imp = pd.Series(booster.feature_importance("gain"), index=X.columns)
            importances.append(imp / imp.sum())
            print(f"  {name} {year}: fit {info['fit_rows']} rows → best_iter {info['best_iter']}")
        pred = pd.concat(preds)
        pred_years = pred.index.get_level_values("date").year

        out = {"horizon_sessions": h, "cost_round_trip_bp": round(cost_rt * 1e4, 2), "folds": folds}
        for seg, mask in (("walk_forward_2016_2025", pred_years < HOLDOUT_YEAR),
                          ("holdout_2026", pred_years == HOLDOUT_YEAR)):
            pr = pred[mask]
            ic, ric = daily_ic(pr, y)
            port = portfolio(pr, y, h, cost_rt)
            ppy = TRADING_DAYS / h
            seg_out = {"ic": ic_summary(ic, h), "rank_ic": ic_summary(ric, h)}
            for col in ("long_gross", "long_net", "ls_gross", "ls_net", "universe", "universe_net"):
                seg_out[col] = perf(port[col], ppy)
            seg_out["long_excess_vs_universe"] = perf(port["long_gross"] - port["universe"], ppy)
            seg_out["breakeven_cost_bp_long"] = round((port["long_gross"].mean()) * 1e4, 2)
            # Baselines with no ML, same portfolio rules (scored on the same rows).
            base = {}
            feats_seg = X.loc[pr.index]
            # reversal_today: bet against today's open→close move; momentum_20d: close / close 20 sessions ago.
            for bname, score in (("reversal_today", -feats_seg["KMID"].astype(float)),
                                 ("momentum_20d", 1 / feats_seg["ROC20"].astype(float))):
                bport = portfolio(score, y, h, cost_rt)
                bic, _ = daily_ic(score, y)
                base[bname] = {"ic_mean": round(float(bic.iloc[::h].mean()), 4),
                               "long_net": perf(bport["long_net"], ppy),
                               "long_excess_vs_universe": perf(bport["long_gross"] - bport["universe"], ppy)}
                if seg.startswith("walk"):
                    trial_srs.append(float(bport["long_net"].mean() / bport["long_net"].std()))
            seg_out["baselines"] = base
            if seg.startswith("walk"):
                for col in ("long_net", "ls_net"):
                    trial_srs.append(float(port[col].mean() / port[col].std()))
                seg_out["psr_long_net"] = round(psr(port["long_net"]), 3)
                seg_out["psr_ls_net"] = round(psr(port["ls_net"]), 3)
                port.to_csv(run / f"portfolio_{name}.csv")
            out[seg] = seg_out
        report["labels"][name] = out

    # Deflated Sharpe: benchmark SR = expected best of the trials we ran (model and baselines, both labels).
    sr0 = deflated_sr_benchmark(trial_srs)
    report["deflated_sharpe"] = {"trials": len(trial_srs), "sr0_per_period": round(sr0, 4)}
    for name, h in HORIZON.items():
        port = pd.read_csv(run / f"portfolio_{name}.csv", index_col=0)
        report["deflated_sharpe"][f"{name}_long_net_dsr"] = round(psr(port["long_net"], sr0), 3)
        report["deflated_sharpe"][f"{name}_ls_net_dsr"] = round(psr(port["ls_net"], sr0), 3)

    imp = pd.concat(importances, axis=1).mean(axis=1).sort_values(ascending=False)
    report["top_features_by_gain"] = {k: round(float(v), 4) for k, v in imp.head(20).items()}

    # Production model: MIS label, trained on everything with a label, early-stopped on the last year.
    y_norm = cs_rank_norm(labels["MIS"])
    last = dates.max()
    latest_m = dates == last
    p_latest, booster, info = fit_predict(X, y_norm, dates, str((last + pd.Timedelta(days=1)).date()), latest_m, 1)
    models = HERE / "models"
    models.mkdir(exist_ok=True)
    booster.save_model(str(models / "lgb_alpha158_mis.txt"), num_iteration=booster.best_iteration)
    scores = p_latest.droplevel("date").sort_values(ascending=False)
    scores.to_csv(models / "scores_latest.csv", header=["score"])
    report["production_model"] = {**info, "features_date": str(last.date()),
                                  "top10_for_next_session": list(scores.index[:TOP_K])}

    report["runtime_s"] = round(time.time() - t0)
    (run / "report.json").write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps({k: v for k, v in report.items() if k != "params"}, indent=1, default=str)[:12000])
    print(f"\nrun saved to {run}")


if __name__ == "__main__":
    main()
