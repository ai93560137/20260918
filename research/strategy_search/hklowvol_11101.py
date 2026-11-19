"""[IDEAS #11101] 假設 R88：港股低波幅異象（恒指成分股波幅最低三分一 vs 恒指總回報）。規格同門檻以 IDEAS 預先登記為準（11-18 02:42 UTC），只測一次。
數據同 #11058：Yahoo 日線＋派息（hdiv_1651.fetch）；成分股名單＝富途派息檔（DIV_DIR 快取，只讀 GCS）。
用法：DIV_DIR=<富途派息快取> python3 research/strategy_search/hklowvol_11101.py → HKLOWVOL_11101.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H        # noqa: E402
import hkpaydate_11007 as P  # noqa: E402

OUT = os.path.join(HERE, "HKLOWVOL_11101.md")
START, END, COST, SPLIT, HSI_DY = "2009-01-01", "2026-10-31", 0.0035, "2018-01-01", 0.035


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 else float("nan")


def main():
    codes = sorted(set(P.ann().code.str[-4:])); TR = {}
    for c4 in codes:
        try:
            c, dv = H.fetch(c4 + ".HK")
        except Exception as exc:  # noqa: BLE001
            print("冇數據", c4, str(exc)[:50]); continue
        c = c[c.index <= END]; d = dv.reindex(c.index).fillna(0) if len(dv) else pd.Series(0.0, index=c.index)
        r = ((c + d) / c.shift(1) - 1).where(lambda x: x.abs() < 0.5); TR[c4] = r
    R = pd.DataFrame(TR).sort_index(); hsi, _ = H.fetch("^HSI"); hsi = hsi[hsi.index <= END]
    me = R.index[R.index.to_series().groupby(R.index.to_period("M")).transform("max") == R.index]; me = me[me >= pd.Timestamp(START) - pd.offsets.MonthEnd(1)]
    out_rows = {}
    for win in (252, 126):
        vol = R.rolling(win, min_periods=int(win * 200 / 252)).std(); A, LS = {}, {}
        for i in range(len(me) - 1):
            t0, t1 = me[i], me[i + 1]; v = vol.loc[t0].dropna()
            seg = R[(R.index > t0) & (R.index <= t1)]; fwd = (1 + seg.fillna(0)).prod() - 1; ok = v.index[seg[v.index].notna().sum() > 0]
            v = v[ok]
            if len(v) < 30:
                continue
            k = len(v) // 3; lo, hi = v.nsmallest(k).index, v.nlargest(k).index
            h = hsi.asof(t1) / hsi.asof(t0) - 1 + HSI_DY / 12
            A[t1] = fwd[lo].mean() - h - COST; LS[t1] = fwd[lo].mean() - fwd[hi].mean()
        out_rows[win] = (pd.Series(A), pd.Series(LS))
    X, LSX = out_rows[252]; X6 = out_rows[126][0]
    a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = np.sign(a.mean()) == np.sign(b.mean()) and b.mean() >= 0.5 * a.mean(); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = X6.mean() > 0
    ok = c1 and c2 and c3 and c4
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    out = ["# #11101：假設 R88 港股低波幅異象", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；現任恒指成分股 {R.shape[1]} 隻（有倖存者偏差，對假設不利）；每月調倉；低波幅三分一等權 − 恒指總回報 − 每月 0.35%；只讀研究，只測一次", "",
           "| 組 | 月數 | 每月 | t | 為正 | 年化 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**低波幅 − 恒指（252 日）**", X), ("前半（–2017）", a), ("後半（2018 起）", b), ("最近 3 年", l3), ("最近 12 個月", l12),
                   ("126 日波幅", X6), ("低波幅 − 高波幅（未扣成本，參考）", LSX)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {pc(12 * x.mean())} |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 126 日：{'✓' if c4 else '✗'}",
            "- 按年：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
