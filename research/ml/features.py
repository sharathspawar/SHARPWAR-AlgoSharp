"""
Alpha158 features (Microsoft Qlib, MIT licence), re-implemented in pandas/numpy from the
expressions in qlib/contrib/data/loader.py (Alpha158DL). See docs/research/qlib.md §2.1.

157 features: VWAP0 is dropped because daily Yahoo candles have no true VWAP (Qlib's own MLP
config drops it the same way). Every feature uses data up to and including day t only.

Qlib operator semantics reproduced here:
  Ref(x, d)        value d rows ago
  Mean/Std/Sum/Max/Min/Quantile over the last d rows (Std uses ddof=1, as pandas/Qlib)
  Slope/Rsquare/Resi  OLS of x on time index 0..d-1 over the window; Resi = last residual
  Rank(x, d)       percentile rank of the latest value inside the window
  IdxMax/IdxMin    1-based position of the max/min inside the window
  Corr(a, b, d)    rolling Pearson correlation
"""
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

WINDOWS = (5, 10, 20, 30, 60)
EPS = 1e-12


def _window_op(values: np.ndarray, d: int, fn) -> np.ndarray:
    """Apply fn(windows[n, d]) -> [n] over trailing windows; first d-1 rows are NaN."""
    out = np.full(values.shape[0], np.nan)
    if values.shape[0] >= d:
        out[d - 1:] = fn(sliding_window_view(values, d))
    return out


def _slope_r2_resi(y: np.ndarray, d: int):
    x = np.arange(d, dtype=float)
    xm = x.mean()
    sxx = ((x - xm) ** 2).sum()

    def stats(w):
        ym = w.mean(axis=1, keepdims=True)
        sxy = ((x - xm) * (w - ym)).sum(axis=1)
        syy = ((w - ym) ** 2).sum(axis=1)
        slope = sxy / sxx
        r2 = np.where(syy > 0, sxy ** 2 / (sxx * syy + EPS), np.nan)
        resi = w[:, -1] - (ym[:, 0] + slope * (x[-1] - xm))
        return np.stack([slope, r2, resi])

    out = np.full((3, y.shape[0]), np.nan)
    if y.shape[0] >= d:
        w = sliding_window_view(y, d)
        nan_rows = np.isnan(w).any(axis=1)
        s = stats(np.nan_to_num(w))
        s[:, nan_rows] = np.nan
        out[:, d - 1:] = s
    return out


def alpha158(df: pd.DataFrame) -> pd.DataFrame:
    """Features for ONE symbol. df: date-sorted columns open, high, low, close, volume."""
    o, h, l, c, v = (df[k].astype(float) for k in ("open", "high", "low", "close", "volume"))
    f = {}
    rng = h - l + EPS
    f["KMID"] = (c - o) / o
    f["KLEN"] = (h - l) / o
    f["KMID2"] = (c - o) / rng
    f["KUP"] = (h - np.maximum(o, c)) / o
    f["KUP2"] = (h - np.maximum(o, c)) / rng
    f["KLOW"] = (np.minimum(o, c) - l) / o
    f["KLOW2"] = (np.minimum(o, c) - l) / rng
    f["KSFT"] = (2 * c - h - l) / o
    f["KSFT2"] = (2 * c - h - l) / rng
    f["OPEN0"] = o / c
    f["HIGH0"] = h / c
    f["LOW0"] = l / c

    c_prev = c.shift(1)
    up = np.maximum(c - c_prev, 0)
    dn = np.maximum(c_prev - c, 0)
    absd = (c - c_prev).abs()
    v_prev = v.shift(1)
    vup = np.maximum(v - v_prev, 0)
    vdn = np.maximum(v_prev - v, 0)
    vabs = (v - v_prev).abs()
    logv = np.log(v + 1)
    ret = c / c_prev
    logvr = np.log(v / v_prev + 1)
    wv = (c / c_prev - 1).abs() * v
    both = c.notna() & c_prev.notna()
    gt = (c > c_prev).astype(float).where(both)
    lt = (c < c_prev).astype(float).where(both)
    carr, harr, larr = c.to_numpy(), h.to_numpy(), l.to_numpy()

    for d in WINDOWS:
        roll_c = c.rolling(d)
        maxh = h.rolling(d).max()
        minl = l.rolling(d).min()
        slope, r2, resi = _slope_r2_resi(carr, d)
        imax = _window_op(harr, d, lambda w: np.argmax(w, axis=1) + 1.0)
        imin = _window_op(larr, d, lambda w: np.argmin(w, axis=1) + 1.0)
        f[f"ROC{d}"] = c.shift(d) / c
        f[f"MA{d}"] = roll_c.mean() / c
        f[f"STD{d}"] = roll_c.std() / c
        f[f"BETA{d}"] = slope / c
        f[f"RSQR{d}"] = r2
        f[f"RESI{d}"] = resi / c
        f[f"MAX{d}"] = maxh / c
        f[f"MIN{d}"] = minl / c
        f[f"QTLU{d}"] = roll_c.quantile(0.8) / c
        f[f"QTLD{d}"] = roll_c.quantile(0.2) / c
        f[f"RANK{d}"] = roll_c.rank(pct=True)
        f[f"RSV{d}"] = (c - minl) / (maxh - minl + EPS)
        f[f"IMAX{d}"] = imax / d
        f[f"IMIN{d}"] = imin / d
        f[f"IMXD{d}"] = (imax - imin) / d
        f[f"CORR{d}"] = c.rolling(d).corr(logv)
        f[f"CORD{d}"] = ret.rolling(d).corr(logvr)
        f[f"CNTP{d}"] = gt.rolling(d).mean()
        f[f"CNTN{d}"] = lt.rolling(d).mean()
        f[f"CNTD{d}"] = f[f"CNTP{d}"] - f[f"CNTN{d}"]
        sabs = absd.rolling(d).sum() + EPS
        f[f"SUMP{d}"] = up.rolling(d).sum() / sabs
        f[f"SUMN{d}"] = dn.rolling(d).sum() / sabs
        f[f"SUMD{d}"] = (up.rolling(d).sum() - dn.rolling(d).sum()) / sabs
        f[f"VMA{d}"] = v.rolling(d).mean() / (v + EPS)
        f[f"VSTD{d}"] = v.rolling(d).std() / (v + EPS)
        f[f"WVMA{d}"] = wv.rolling(d).std() / (wv.rolling(d).mean() + EPS)
        vsabs = vabs.rolling(d).sum() + EPS
        f[f"VSUMP{d}"] = vup.rolling(d).sum() / vsabs
        f[f"VSUMN{d}"] = vdn.rolling(d).sum() / vsabs
        f[f"VSUMD{d}"] = (vup.rolling(d).sum() - vdn.rolling(d).sum()) / vsabs

    out = pd.DataFrame(f, index=df.index)
    return out.replace([np.inf, -np.inf], np.nan)


FEATURE_NAMES = None  # filled on first build


def build(panel: pd.DataFrame) -> pd.DataFrame:
    """panel: long format with date, symbol, open, high, low, close, volume. Returns features indexed by (date, symbol)."""
    parts = []
    for sym, g in panel.sort_values("date").groupby("symbol", sort=False):
        g = g.set_index("date")
        feats = alpha158(g)
        feats["symbol"] = sym
        parts.append(feats)
    out = pd.concat(parts).reset_index().set_index(["date", "symbol"]).sort_index()
    return out.astype("float32")
