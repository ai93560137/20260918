"""[IDEAS #1672] 假設 H85：高息港股除淨前 10 日做多、沽恒指對沖——交易口徑同基金關。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/fund_1672.py → FUND_1672.md（要先跑過 fund_1464.py）"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import fund_1464 as F      # noqa: E402
import fund_1467 as G      # noqa: E402
import fund_1470 as F3     # noqa: E402
import hdiv_1651 as H      # noqa: E402
import hdiv2_1652 as H2    # noqa: E402

OUT = os.path.join(HERE, "FUND_1672.md")
COST = 0.0050
ts = H.ts


def book():
    hc, _ = H.fetch("^HSI"); hsi = hc.pct_change(); legs = []
    for code in H.TREAT + H.CTRL + H2.NEW:
        try:
            c, dv = H.fetch(code + ".HK")
        except Exception:  # noqa: BLE001
            continue
        x = (c.pct_change() - hsi.reindex(c.index)).dropna(); idx = x.index
        for d, amt in dv.items():
            k = idx.searchsorted(d)
            if k >= len(idx) or idx[k] != d or k < 11 or d < pd.Timestamp("2008-01-01") or d > pd.Timestamp("2026-10-15") or amt / c.iloc[c.index.searchsorted(d) - 1] < 0.01:
                continue
            w = x.iloc[k - 10:k]
            if w.abs().max() > 0.3:
                continue
            legs.append(w - COST / 10)
    D = pd.concat(legs, axis=1); return D.mean(axis=1).sort_index(), D.count(axis=1).sort_index(), len(legs)


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    d, n, ne = book(); m = d.groupby(d.index.to_period("M")).sum(); idx_all = pd.period_range(m.index[0], "2026-10", freq="M"); m = m.reindex(idx_all).fillna(0.0); k = len(m) // 3; third = [m.iloc[:k], m.iloc[k:2 * k], m.iloc[2 * k:]]; m5 = m[m.index >= "2021-11"]
    solo = m.mean() > 0 and ts(m) >= 3 and all(x.mean() > 0 for x in third) and m5.mean() > 0; yrs = len(m) / 12
    L = ["# #1672：高息港股除淨前 10 日做多、沽恒指對沖——交易口徑同基金關（樣本內評估）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；55 隻、{ne} 個事件；每日組合＝當日有倉事件嘅平均超額回報；每個事件扣 {100 * COST:.2f}%；有倉日數 {len(d)}（佔交易日約 {100 * len(d) / (yrs * 245):.0f}%），有倉日平均同時 {n.mean():.1f} 個事件；只讀研究", "",
         "## 單獨關", "", "| 期間 | 月數 | 每月淨回報（t） | 為正月份 | 最差一個月 | 年化 Sharpe |", "|---|---|---|---|---|---|"]
    for lab, x in (("2008–2026", m), (f"{third[0].index[0]}–{third[0].index[-1]}", third[0]), (f"{third[1].index[0]}–{third[1].index[-1]}", third[1]), (f"{third[2].index[0]}–{third[2].index[-1]}", third[2]), ("最近 5 年", m5)):
        L.append(f"| {lab} | {len(x)} | {pc(x.mean())}（{ts(x):+.2f}） | {100 * (x > 0).mean():.0f}% | {pc(x.min())} | {x.mean() / x.std() * np.sqrt(12):.2f} |")
    L += ["", f"- 每年淨回報合計約 {100 * m.sum() / yrs:+.2f}%（按有倉時 100% 名義、冇槓桿）；單獨關 → **{'✓' if solo else '✗'}**", ""]
    m0, idx, target = G.base(); st = m.reindex(idx).fillna(0.0)
    ok = F3.judge(L, "基金關", st, m0, target, solo, f"每月淨 {pc(m.mean())}（t {ts(m):+.2f}）", pd.Period(f"{F.SPLIT}-01", "M"))
    L += ["- 按年淨回報合計（%）：" + "；".join(f"{y} {100 * v:+.1f}" for y, v in m.groupby(m.index.year).sum().items()), "", f"## 總結：{'✅ 合格（樣本內；只出影子提案，要前向驗證）' if ok else '❌ 唔合格'}", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
