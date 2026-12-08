"""Check the vectorised Alpha158 operators against slow, obviously-correct loops."""
import numpy as np
import pandas as pd

import features


def reference(df, d):
    c, h, l = df["close"].to_numpy(), df["high"].to_numpy(), df["low"].to_numpy()
    n = len(c)
    out = {k: np.full(n, np.nan) for k in ("BETA", "RSQR", "RESI", "IMAX", "IMIN", "RANK")}
    x = np.arange(d)
    for i in range(d - 1, n):
        w = c[i - d + 1:i + 1]
        slope, intercept = np.polyfit(x, w, 1)
        fit = intercept + slope * x
        ss_res = ((w - fit) ** 2).sum()
        ss_tot = ((w - w.mean()) ** 2).sum()
        out["BETA"][i] = slope / c[i]
        out["RSQR"][i] = 1 - ss_res / ss_tot
        out["RESI"][i] = (w[-1] - fit[-1]) / c[i]
        out["IMAX"][i] = (np.argmax(h[i - d + 1:i + 1]) + 1) / d
        out["IMIN"][i] = (np.argmin(l[i - d + 1:i + 1]) + 1) / d
        out["RANK"][i] = (pd.Series(w).rank(pct=True).iloc[-1])
    return out


def test_matches_reference():
    rng = np.random.default_rng(0)
    n = 200
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    o = c * (1 + rng.normal(0, 0.005, n))
    h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.01, n)))
    l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.01, n)))
    v = rng.integers(1e5, 1e6, n).astype(float)
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v})
    f = features.alpha158(df)
    assert f.shape[1] == 157
    for d in features.WINDOWS:
        ref = reference(df, d)
        for k, arr in ref.items():
            got = f[f"{k}{d}"].to_numpy()
            ok = ~np.isnan(arr)
            assert np.allclose(got[ok], arr[ok], rtol=1e-6, atol=1e-9), (k, d)
            assert np.isnan(got[:d - 1]).all(), (k, d)
    # no look-ahead: features at row t unchanged when future rows are altered
    df2 = df.copy()
    df2.iloc[150:, :] *= 3
    f2 = features.alpha158(df2)
    assert np.allclose(f.iloc[:150].fillna(0), f2.iloc[:150].fillna(0))


if __name__ == "__main__":
    test_matches_reference()
    print("features OK: 157 features, operators match reference, no look-ahead")
