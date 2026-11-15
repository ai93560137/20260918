"""[IDEAS #1705] 假設 H118：東京定盤前（9:00→9:55）USDJPY——星期幾同「五十日」。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/tokyodow_1705.py → TOKYODOW_1705.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM   # noqa: E402
import fund_1473 as G      # noqa: E402
import premia_1453 as PM   # noqa: E402

OUT = os.path.join(HERE, "TOKYODOW_1705.md")
COST = 0.00008


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 15 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    t, c = FM.load("USDJPY"); nk = PM.series("^N225"); bd = nk.index[(nk.index >= "2022-09-01") & (nk.index <= "2026-10-31")]; rank = pd.Series(bd, index=bd).groupby(bd.to_period("M")).cumcount() + 1
    f = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=9)).tz_localize("Asia/Tokyo").timestamp()) for d in bd]); A = pd.Series(FM.px_at(t, c, f + 3300) / FM.px_at(t, c, f) - 1, index=bd).dropna(); A = A[rank.reindex(A.index) != 2]
    got = pd.Series([d.date() in G.gotobi(d.year, d.month) for d in A.index], index=A.index); new = A.index >= "2024-01-01"
    out = ["# #1705：假設 H118 東京定盤前（9:00→9:55）USDJPY——星期幾同五十日", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 M1；已剔走每月第 2 個營業日；單位：點子；只讀研究", "",
           "| 格 | 2022-09–2023（t，次數） | 2024 起（t，次數） | 兩段差異（Welch t） | 2024 起扣成本（t） |", "|---|---|---|---|---|"]
    hit = False
    for lab, m in [(f"星期{'一二三四五'[k]}", A.index.dayofweek == k) for k in range(5)] + [("五十日", got.values), ("非五十日", ~got.values)]:
        a, o = A[m & new], A[m & ~new]; out.append(f"| {lab} | {bp(o.mean())}（{ts(o):+.2f}，{len(o)}） | {bp(a.mean())}（{ts(a):+.2f}，{len(a)}） | {welch(a, o):+.2f} | {bp(a.mean() - COST)}（{ts(a - COST):+.2f}） |")
        if lab != "非五十日" and abs(ts(a)) >= 3.2 and (abs(welch(a, o)) >= 2 or (abs(ts(o)) >= 2 and a.mean() * o.mean() > 0)):
            hit = True
    out += ["", f"- 判決：**{'✅ 有線索（要再驗）' if hit else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
