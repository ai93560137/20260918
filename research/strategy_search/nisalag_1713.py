"""[IDEAS #1713] 假設 H126：用「已公佈」嘅基金申購額做訊號——東京定盤前 USDJPY。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisalag_1713.py → NISALAG_1713.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM     # noqa: E402
import hkreopen_1658 as HR   # noqa: E402
import nisaflow_1710 as NF   # noqa: E402

OUT = os.path.join(HERE, "NISALAG_1713.md")
COST = 0.00008


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    F = pd.DataFrame({n: NF.flow(fn) for n, fn in NF.FUNDS.items()}).dropna().sum(axis=1); F = F[(F.index >= "2023-12-20") & (F.index <= "2026-10-31")]; days = F.index; rank = pd.Series(days, index=days).groupby(days.to_period("M")).cumcount() + 1
    t, c = FM.load("USDJPY"); f = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=9)).tz_localize("Asia/Tokyo").timestamp()) for d in days]); A = pd.Series(FM.px_at(t, c, f + 3300) / FM.px_at(t, c, f) - 1, index=days)
    J = pd.DataFrame({"A": A, "S": F.shift(1), "k": rank}).dropna(); J = J[J.index >= "2024-01-01"]; X = J[J.k != 2]; b, tt, _ = HR.ols(X.S / 1e3, X.A * 1e4); q = pd.qcut(X.S, 5, labels=["最低", "低", "中", "高", "最高"]); top = X[q == "最高"]; n = top.A - COST
    out = ["# #1713：假設 H126 用「已公佈」嘅基金申購額做訊號——東京 9:00→9:55 USDJPY", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；S＝前一個營業日入帳（前一晚公佈）嘅兩隻基金淨申購額；剔走每月第 2 個營業日；{len(X)} 日；單位：點子；只讀研究", "",
           f"- 斜率（每千億日圓）{b:+.2f}（White t {tt:+.2f}）；申購額一階自相關 {F.autocorr(1):+.2f}", "", "| S 分組 | 日數 | S 平均（億） | A 平均（t） |", "|---|---|---|---|"]
    for lab, g in X.groupby(q, observed=True):
        out.append(f"| {lab} | {len(g)} | {g.S.mean():,.0f} | {bp(g.A.mean())}（{ts(g.A):+.2f}） |")
    l12, l3 = n[n.index >= "2025-11-01"], n[n.index >= "2023-11-01"]; sup = b > 0 and tt >= 2.5 and top.A.mean() > 0 and ts(top.A) >= 3; alive = l12.mean() > 0 and l3.mean() > 0; mon = sup and alive and ts(n) >= 2.5
    out += ["", f"- 最高五分一扣成本：全期 {bp(n.mean())}（t {ts(n):+.2f}）；最近 12 個月 {bp(l12.mean())}（{len(l12)} 日）；按年 " + "、".join(f"{y} {bp(g.mean())}" for y, g in n.groupby(n.index.year)), f"- 支持 {'✓' if sup else '✗'}；仲有效 {'✓' if alive else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
