"""[IDEAS #11116] 商品回報季節性樣本外（#11115 冇用過嘅 13 隻商品）。規格同門檻以 IDEAS #11116 預先登記為準，只測一次。
用法：python3 research/strategy_search/season_11116.py → SEASON_11116.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import season_11115 as S  # noqa: E402

OUT = os.path.join(HERE, "SEASON_11116.md")
NEW = ["LE=F", "HE=F", "GF=F", "CT=F", "CC=F", "OJ=F", "HO=F", "RB=F", "ZO=F", "ZR=F", "ZL=F", "ZM=F", "KE=F"]


def main():
    P = pd.DataFrame({k: S.X.monthly(k) for k in NEW}); x = S.season(P); xe = S.season(P.drop(columns=["HO=F", "RB=F"]))
    old = S.season(pd.DataFrame({k: S.X.monthly(k) for k in S.X.CM})); corr = float(pd.concat([x, old], axis=1).dropna().corr().iloc[0, 1])
    mid = x.index[len(x) // 2]; a, b = x[x.index < mid], x[x.index >= mid]; l12, l3 = x[x.index >= "2025-11-01"].sum(), x[x.index >= "2023-11-01"].sum()
    t = S.tstat(x); ok = x.mean() > 0 and t >= 2.5 and np.sign(a.mean()) == np.sign(b.mean()) and l12 > 0 and l3 > 0
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    L = ["# #11116：商品回報季節性樣本外（13 隻未用過嘅商品）", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；規則同 #11115；{x.index[0]:%Y-%m}–{x.index[-1]:%Y-%m}；只讀研究，只測一次", "",
         "| 版本 | 月數 | 每月平均 | 年化 Sharpe | t | 前半／後半每月 | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|---|---|"]
    for lab, y in (("**新宇宙 13 隻（主判）**", x), ("剔走取暖油、汽油（11 隻）", xe), ("對照：#11115 原商品腿", old)):
        m_ = y.index[len(y) // 2]
        L.append(f"| {lab} | {len(y)} | {pc(y.mean())} | {y.mean() / y.std() * np.sqrt(12):+.2f} | {S.tstat(y):+.2f} | {pc(y[y.index < m_].mean())}／{pc(y[y.index >= m_].mean())} | {pc(y[y.index >= '2023-11-01'].sum())} | {pc(y[y.index >= '2025-11-01'].sum())} |")
    L += ["", f"- 同 #11115 商品腿每月相關 {corr:+.2f}", "",
          f"## 判決（預先登記）：{'✅ 商品季節性樣本外成立（觀察級，要紙上前向）' if ok else '❌ 唔過 → #11115 商品類當運氣'}",
          f"- t {t:+.2f}；前後半 {pc(a.mean())}／{pc(b.mean())}；最近 12 個月 {pc(l12)}、最近 3 年 {pc(l3)}", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
