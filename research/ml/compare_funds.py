"""
Our monthly momentum strategy (backtest) vs real index funds (actual NAVs, after fund expenses).

Funds (direct growth plans; NAVs from api.mfapi.in, which mirrors AMFI):
  118741 Nippon India Index Fund – Nifty 50                  (from Jan 2013)
  120684 ICICI Prudential Nifty Next 50 Index Fund           (from Jan 2013)
  147622 Motilal Oswal Nifty Midcap 150 Index Fund           (from Sep 2019)
  148703 UTI Nifty 200 Momentum 30 Index Fund                (from Mar 2021)

Fairness notes printed with the results:
  * the strategy is a BACKTEST on today's large caps (survivorship bias flatters it, momentum most);
    the funds are real track records;
  * fund tax: lump sum held throughout, 12.5% LTCG on the gain above ₹1.25L, paid once at the end;
    strategy tax: approximate yearly STCG/LTCG (longterm.py), shown both with and without it.

Usage:  python compare_funds.py
"""
import json
import math
import pathlib

import pandas as pd

DATA = pathlib.Path(__file__).parent / "data"
FUNDS = {"118741": "Nifty 50 index fund", "120684": "Nifty Next 50 index fund",
         "147622": "Nifty Midcap 150 index fund", "148703": "Nifty200 Momentum 30 index fund"}
CAP = 500_000


def nav(code):
    d = json.loads((DATA / "funds" / f"{code}.json").read_text())["data"]
    s = pd.Series({pd.to_datetime(x["date"], format="%d-%m-%Y"): float(x["nav"]) for x in d}).sort_index()
    return s[~s.index.duplicated()]


def strat(tag):
    s = pd.read_csv(DATA / f"lt_equity_mom12_1_regime_500000{tag}.csv", index_col=0, parse_dates=True)["equity"]
    return s


def stats(s, start, end):
    s = s.loc[start:end].dropna()
    r = s.pct_change().dropna()
    yrs = (s.index[-1] - s.index[0]).days / 365.25
    growth = s.iloc[-1] / s.iloc[0]
    return {"cagr": (growth ** (1 / yrs) - 1) * 100, "vol": r.std() * math.sqrt(248) * 100,
            "sharpe": r.mean() / r.std() * math.sqrt(248), "maxdd": (s / s.cummax() - 1).min() * 100,
            "final": CAP * growth, "years": yrs}


def fund_after_tax(final):
    gain = final - CAP
    return final - 0.125 * max(0.0, gain - 125_000)


def table(title, start, end, series):
    print(f"\n### {title}: {start} → {end}  (₹5,00,000 lump sum)")
    print(f"{'':48s} {'CAGR':>6s} {'Sharpe':>6s} {'MaxDD':>7s} {'Value pre-tax':>14s} {'after tax':>12s}")
    for name, (s, kind) in series.items():
        st = stats(s, start, end)
        if kind == "fund":
            after = fund_after_tax(st["final"])
        elif kind == "strategy_taxed":
            after = st["final"]           # yearly tax already paid inside the backtest
        else:
            after = float("nan")
        print(f"{name:48s} {st['cagr']:5.1f}% {st['sharpe']:6.2f} {st['maxdd']:6.1f}% {st['final']:14,.0f} {after:12,.0f}")


def main():
    funds = {FUNDS[c]: nav(c) for c in FUNDS}
    s_tax = strat("")
    s_notax = strat("_notax")
    s_bias_tax = strat("_2010-03-31")
    s_bias_notax = strat("_2010-03-31_notax")
    series_all = {
        "Strategy: momentum + filter (106 stocks)": (s_notax, "strategy_pre"),
        "  … after approx. yearly tax": (s_tax, "strategy_taxed"),
        "Strategy, 93 stocks listed by 2010 (less bias)": (s_bias_notax, "strategy_pre"),
        "  … after approx. yearly tax": (s_bias_tax, "strategy_taxed"),
    }
    # keys must be unique
    series_all = {
        "Strategy: momentum + filter (106 stocks)": (s_notax, "strategy_pre"),
        "  after approx. yearly tax (106)": (s_tax, "strategy_taxed"),
        "Strategy, 93 stocks listed by 2010 (less bias)": (s_bias_notax, "strategy_pre"),
        "  after approx. yearly tax (93)": (s_bias_tax, "strategy_taxed"),
    }
    end = min(s_tax.index[-1], min(f.index[-1] for f in funds.values()))
    w1 = {**series_all, **{k: (v, "fund") for k, v in funds.items() if k != "Nifty Midcap 150 index fund" and k != "Nifty200 Momentum 30 index fund"}}
    table("Since 2013 (Nifty 50 and Next 50 funds)", pd.Timestamp("2013-01-02"), end, w1)
    w2 = {**series_all, **{k: (v, "fund") for k, v in funds.items()}}
    table("Since the momentum fund's launch", pd.Timestamp("2021-03-12"), end, w2)
    print("\nNotes: the strategy is a backtest on today's large caps (survivorship bias flatters it);"
          " funds are real NAVs after expenses. Fund tax = 12.5% of the gain above ₹1.25L, once at the end."
          " Strategy 'pre-tax' ignores tax entirely; its after-tax line pays an approximate tax every year.")


if __name__ == "__main__":
    main()
