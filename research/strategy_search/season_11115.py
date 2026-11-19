"""[IDEAS #11115] 跨資產回報季節性（Keloharju, Linnainmaa & Nyberg 2016）。規格同門檻以 IDEAS #11115 預先登記為準，只測一次。
用法：python3 research/strategy_search/season_11115.py → SEASON_11115.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import xsmom_11011 as X  # noqa: E402

OUT = os.path.join(HERE, "SEASON_11115.md")
COST = 0.0005


def season(P, ymin=5, ymax=20):
    R = P.pct_change(); R = R.where(R.abs() < 0.5); R = R[R.index <= "2026-10-31"]
    S = pd.DataFrame(np.nan, index=R.index, columns=R.columns)
    for m in range(1, 13):
        Rm = R[R.index.month == m]
        S.loc[Rm.index] = Rm.shift(1).rolling(ymax, min_periods=ymin).mean().values
    w = pd.DataFrame(0.0, index=R.index, columns=R.columns)
    for d in R.index:
        s = S.loc[d].dropna(); s = s[R.loc[d, s.index].notna()]
        if len(s) < 6:
            continue
        k = len(s) // 3; w.loc[d, s.nlargest(k).index] = 1.0 / k; w.loc[d, s.nsmallest(k).index] = -1.0 / k
    act = w.abs().sum(axis=1) > 0
    net = (w * R.fillna(0)).sum(axis=1) - COST * w.diff().abs().sum(axis=1).fillna(0)
    return net[act]


def tstat(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


def main():
    P = {"股指": pd.DataFrame({k: X.monthly(k) for k in X.EQ}), "商品": pd.DataFrame({k: X.monthly(k) for k in X.CM}),
         "外匯": pd.DataFrame({k: X.fx_monthly(*v) for k, v in X.FX.items()})}
    res = {k: season(v) for k, v in P.items()}; res10 = {k: season(v, 5, 10) for k, v in P.items()}
    comb = pd.DataFrame(res).mean(axis=1, skipna=True).dropna(); comb10 = pd.DataFrame(res10).mean(axis=1, skipna=True).dropna()
    mom = {}
    for k, v in P.items():
        v = v[(v.index >= "1999-01-01") & (v.index <= "2026-10-31")]; r, _ = X.xs(v); mom[k] = r
    momc = pd.DataFrame(mom).mean(axis=1).dropna(); corr = float(pd.concat([comb, momc], axis=1).dropna().corr().iloc[0, 1])
    mid = comb.index[len(comb) // 2]; a, b = comb[comb.index < mid], comb[comb.index >= mid]
    l12, l3 = comb[comb.index >= "2025-11-01"].sum(), comb[comb.index >= "2023-11-01"].sum()
    npos = sum(v.mean() > 0 for v in res.values())
    ok = comb.mean() > 0 and tstat(comb) >= 2.5 and np.sign(a.mean()) == np.sign(b.mean()) and l12 > 0 and l3 > 0 and npos >= 2
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    L = ["# #11115：跨資產回報季節性（Keloharju, Linnainmaa & Nyberg 2016）", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；同月份過去 5–20 年平均回報；類別內買最高三分一沽最低三分一；三類等權；扣換手 0.05%；{comb.index[0]:%Y-%m}–{comb.index[-1]:%Y-%m}；只讀研究，只測一次", "",
         "| 版本 | 月數 | 每月平均 | 年化 Sharpe | t | 前半／後半每月 | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|---|---|"]
    rows = [("**合併（主判）**", comb)] + list(res.items()) + [("合併：只用最近 10 年同月", comb10)]
    for lab, x in rows:
        m_ = x.index[len(x) // 2]
        L.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {x.mean() / x.std() * np.sqrt(12):+.2f} | {tstat(x):+.2f} | {pc(x[x.index < m_].mean())}／{pc(x[x.index >= m_].mean())} | {pc(x[x.index >= '2023-11-01'].sum())} | {pc(x[x.index >= '2025-11-01'].sum())} |")
    L += ["", f"- 同 #11011 橫截面動量（波幅調整版）每月相關 {corr:+.2f}（只描述）", "",
          f"## 判決（預先登記）：{'✅ 合格（觀察級，要紙上前向）' if ok else '❌ 唔過'}",
          f"- t {tstat(comb):+.2f}（要 ≥ 2.5）；前後半 {pc(a.mean())}／{pc(b.mean())}；最近 12 個月 {pc(l12)}、最近 3 年 {pc(l3)}；平均為正類別 {npos}／3", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
