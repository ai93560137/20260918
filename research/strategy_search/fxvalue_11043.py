"""[IDEAS #11043] 假設 R44：外匯價值溢價——過去 5 年跌得最多嘅 G10 貨幣之後跑贏。規格同門檻以 IDEAS 預先登記為準（11-17 12:09 UTC），只測一次。
用法：python3 research/strategy_search/fxvalue_11043.py → FXVALUE_11043.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ratechg_11030 as RC  # noqa: E402  CCY、fx()、rate()

OUT = os.path.join(HERE, "FXVALUE_11043.md")
START, END, TC, SPLIT = "1981-01-01", "2026-10-31", 0.0003, "2004-01-01"


def panel():
    idx = pd.date_range("1971-01-31", END, freq="ME"); us = RC.rate("US").reindex(idx).ffill(limit=2)
    V = pd.DataFrame({k: RC.fx(v[0], v[1]).reindex(idx) for k, v in RC.CCY.items()})
    D = pd.DataFrame({k: RC.rate(v[2]).reindex(idx).ffill(limit=2) for k, v in RC.CCY.items()}).sub(us, axis=0)
    return V, D


def strat(V, D, look=60, carry=True):
    R = V.pct_change(fill_method=None); val = V / V.shift(look) - 1; W = pd.DataFrame(np.nan, index=V.index, columns=V.columns)
    for t in V.index:
        m = val.loc[t].dropna()
        if len(m) < 6:
            continue
        w = pd.Series(0.0, index=V.columns); w[m.nsmallest(3).index] = 1 / 3; w[m.nlargest(3).index] = -1 / 3; W.loc[t] = w
    Wl = W.shift(1); tot = R + (D.shift(1).fillna(0) / 1200 if carry else 0)
    x = (Wl * tot.fillna(0)).sum(axis=1) - TC * Wl.diff().abs().sum(axis=1); x = x[Wl.notna().all(axis=1)]
    return x[(x.index >= START) & (x.index <= END)]


def mom(V):
    R = V.pct_change(fill_method=None); s = V.shift(1) / V.shift(13) - 1; W = pd.DataFrame(np.nan, index=V.index, columns=V.columns)
    for t in V.index:
        m = s.loc[t].dropna()
        if len(m) < 6:
            continue
        w = pd.Series(0.0, index=V.columns); w[m.nlargest(3).index] = 1 / 3; w[m.nsmallest(3).index] = -1 / 3; W.loc[t] = w
    return (W.shift(1) * R.fillna(0)).sum(axis=1)[W.shift(1).notna().all(axis=1)]


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    V, D = panel(); X = strat(V, D); a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    SP = strat(V, D, carry=False); X36, X84 = strat(V, D, 36), strat(V, D, 84); M = mom(V); corr = float(pd.concat([X, M], axis=1).dropna().corr().iloc[0, 1])
    sh, ts = RC.sh, RC.ts
    c1 = sh(X) >= 0.4 and ts(X) >= 2.5; c2 = sh(a) > 0.2 and sh(b) > 0.2 and sh(b) >= 0.8 * sh(a); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = SP.mean() > 0; c5 = sh(X36) > 0 and sh(X84) > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11043：假設 R44 外匯價值溢價（5 年反向）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；9 種貨幣對美元；V＝過去 60 個月匯價回報；買最低 3 隻、沽最高 3 隻；回報＝匯價＋息差÷12（有利率先計）；扣換手 0.03%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 版本 | 月數 | 年化 | Sharpe | t | 前半 Sharpe | 後半 Sharpe | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|---|---|---|"]
    for lab, x in (("**主：60 個月**", X), ("只計匯價", SP), ("回望 36 個月", X36), ("回望 84 個月", X84)):
        xa, xb = x[x.index < SPLIT], x[x.index >= SPLIT]
        out.append(f"| {lab} | {len(x)} | {pc(x.mean() * 12)} | {sh(x):+.2f} | {ts(x):+.2f} | {sh(xa):+.2f} | {sh(xb):+.2f} | {pc(x[x.index >= '2023-11-01'].sum())} | {pc(x[x.index >= '2025-11-01'].sum())} |")
    out += ["", f"- 只報：同外匯 12 個月動量（買 3 沽 3）相關 {corr:+.2f}",
            f"- (1) Sharpe ≥ 0.4、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 只計匯價 > 0：{'✓' if c4 else '✗'}；(5) 36／84 個月：{'✓' if c5 else '✗'}",
            "- 按年：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
