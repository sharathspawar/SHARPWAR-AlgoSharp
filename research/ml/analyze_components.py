import math
import numpy as np
import pandas as pd

df = pd.read_pickle("data/components.pkl")
H = ["r30", "r60", "reod"]
COST_BP = 10.6 + 6.0   # charges + 2×3 bp slippage per round trip

def day_paired(mask, ret):
    """Per day: mean(ret | active) − mean(ret | inactive); t over days."""
    d = pd.DataFrame({"a": mask, "r": ret, "day": df["day"]}).dropna()
    g = d.groupby(["day", "a"])["r"].mean().unstack()
    if True not in g.columns or False not in g.columns:
        return np.nan, np.nan, 0
    diff = (g[True] - g[False]).dropna()
    if len(diff) < 5:
        return np.nan, np.nan, len(diff)
    return diff.mean() * 1e4, diff.mean() / diff.std() * math.sqrt(len(diff)), len(diff)

print("Unconditional mean forward return (all bars, bp):", {h: round(df[h].mean() * 1e4, 2) for h in H})
print(f"Round-trip cost to beat ≈ {COST_BP:.1f} bp\n")
rows = []
for col in [c for c in df.columns if c.startswith(("b_", "s_"))]:
    sign = 1 if col.startswith("b_") else -1          # short ingredients profit when price falls
    active = df[col] != 0
    out = {"ingredient": col, "points": int(df.loc[active, col].iloc[0]) if active.any() else 0,
           "active_%": round(100 * active.mean(), 1)}
    for h in H:
        ret = sign * df[h]
        diff, t, n = day_paired(active, ret)
        out[f"{h} edge_bp"] = round(ret[active].mean() * 1e4, 2) if active.any() else np.nan
        out[f"{h} vs_off_bp"] = round(diff, 2)
        out[f"{h} t"] = round(t, 2)
    rows.append(out)
res = pd.DataFrame(rows).sort_values("r60 t", ascending=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(res.to_string(index=False))
res.to_csv("data/component_edges.csv", index=False)

print("\nBy BUY score bucket (long, bp):")
b = pd.cut(df["buy_score"], [-100, 0, 20, 40, 60, 80, 100, 300])
print((df.groupby(b, observed=True)[H].agg(["mean", "count"]) * [1e4, 1, 1e4, 1, 1e4, 1]).round(2).to_string())
print("\nBy SHORT score bucket (short return, bp):")
s = pd.cut(df["short_score"], [-1, 0, 20, 40, 60, 80, 200])
print((-df.groupby(s, observed=True)[H].mean() * 1e4).round(2).to_string())
print("\nBy decision time (long return, bp):")
print((df.groupby(df["hm"].str[:2])[H].mean() * 1e4).round(2).to_string())
