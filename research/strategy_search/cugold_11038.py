"""[IDEAS #11038] 假設 R39：銅金比上升 → 下個月美債孳息升（債價跌）。規格同門檻以 IDEAS 預先登記為準（11-17 12:03 UTC），只測一次。
用法：python3 research/strategy_search/cugold_11038.py → CUGOLD_11038.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd_1558 as CW   # noqa: E402  price()
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "CUGOLD_11038.md")
START, END, TC, SPLIT = "2001-01-01", "2026-10-31", 0.0002, "2014-01-01"


def monthly():
    cu = PM.series("HG=F"); au = CW.price("stooq:xauusd"); zn = PM.series("ZN=F")
    y = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_DGS10.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); y.index = pd.to_datetime(y.index)
    d = pd.concat([cu.rename("cu"), au.rename("au"), zn.rename("zn"), y.rename("y")], axis=1).ffill(limit=5); d = d[d.index <= END]
    m = d.resample("ME").last(); m["lr"] = np.log(m.cu / m.au); m["rz"] = m.zn.pct_change(fill_method=None); m["dy"] = m.y.diff(); return m


def strat(m, look=3, lag=1):
    S = (m.lr - m.lr.shift(look)); pos = -np.sign(S).shift(lag)
    x = pos * m.rz - TC * pos.diff().abs().fillna(1); return x[(x.index >= START)].dropna(), S


def sh(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(12)) if len(x) > 12 and x.std() > 0 else float("nan")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 12 and x.std() > 0 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    m = monthly(); X, S = strat(m); a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    dy = m.dy.shift(-1); Sx = S[S.index >= START]; up, dn = dy[Sx[Sx > 0].index].mean(), dy[Sx[Sx < 0].index].mean()
    XL, _ = strat(m, lag=2); X1, _ = strat(m, 1); X6, _ = strat(m, 6)
    c1 = sh(X) >= 0.5 and ts(X) >= 2.5; c2 = sh(a) > 0.3 and sh(b) > 0.3 and sh(b) >= 0.8 * sh(a); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = up > 0 and dn < 0
    c5 = sh(XL) > 0; c6 = sh(X1) > 0 and sh(X6) > 0; ok = c1 and c2 and c3 and c4 and c5 and c6
    out = ["# #11038：假設 R39 銅金比上升 → 下個月美債孳息升（債價跌）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；S＝ln(銅÷金) 3 個月變動；S > 0 沽 ZN、S < 0 買，月尾到月尾；扣 0.02%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 版本 | 月數 | 年化 | Sharpe | t | 前半 Sharpe | 後半 Sharpe | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|---|---|---|"]
    for lab, x in (("**主：回望 3 個月**", X), ("訊號遲一個月", XL), ("回望 1 個月", X1), ("回望 6 個月", X6)):
        xa, xb = x[x.index < SPLIT], x[x.index >= SPLIT]
        out.append(f"| {lab} | {len(x)} | {pc(x.mean() * 12)} | {sh(x):+.2f} | {ts(x):+.2f} | {sh(xa):+.2f} | {sh(xb):+.2f} | {pc(x[x.index >= '2023-11-01'].sum())} | {pc(x[x.index >= '2025-11-01'].sum())} |")
    out += ["", f"- 10 年孳息下個月變動：S > 0 之後平均 {100 * up:+.1f} 點子、S < 0 之後 {100 * dn:+.1f} 點子",
            f"- (1) Sharpe ≥ 0.5、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 孳息方向一致：{'✓' if c4 else '✗'}；(5) 遲一個月：{'✓' if c5 else '✗'}；(6) 1／6 個月回望：{'✓' if c6 else '✗'}",
            "- 按年：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
