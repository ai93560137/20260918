"""[IDEAS #1701] 假設 H114：新 NISA 嘅日本股票一面——月頭營業日日經日間時段。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisajp_1701.py → NISAJP_1701.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import localfix_1587 as LF  # noqa: E402
import premia_1453 as PM    # noqa: E402

OUT = os.path.join(HERE, "NISAJP_1701.md")
COST = 0.0002


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    nk = PM.series("^N225"); bd = nk.index[(nk.index >= "2016-01-01") & (nk.index <= "2026-10-31")]; rank = pd.Series(bd, index=bd).groupby(bd.to_period("M")).cumcount() + 1
    D = LF.win("JPNIDXJPY", "Asia/Tokyo", (9, 10, 11, 12, 13, 14)).reindex(bd).dropna(); h9 = LF.win("JPNIDXJPY", "Asia/Tokyo", (9,)).reindex(D.index); h14 = LF.win("JPNIDXJPY", "Asia/Tokyo", (14,)).reindex(D.index); r = rank.reindex(D.index); new = D.index >= "2024-01-01"
    out = ["# #1701：假設 H114 新 NISA 嘅日本股票一面——月頭營業日日經日間時段", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 日經 CFD 每小時買入價；D＝東京 9:00–15:00 合計；只讀研究", "",
           "| 營業日 | 2016–2023 D（t，次數） | 2024 起 D（t，次數） | 對比之前（Welch t） | 對比 2024 起其他日子（Welch t） | 2024 起 9–10 點 | 2024 起 14–15 點 | 2024 起扣成本（t） |", "|---|---|---|---|---|---|---|---|"]
    ok = False
    for j in (1, 2, 3, 4, 5):
        a, old, oth = D[new & (r == j)], D[~new & (r == j)], D[new & (r != j)]
        out.append(f"| 第 {j} 個 | {pc(old.mean())}（{ts(old):+.2f}，{len(old)}） | {pc(a.mean())}（{ts(a):+.2f}，{len(a)}） | {welch(a, old):+.2f} | {welch(a, oth):+.2f} | {pc(h9[new & (r == j)].mean())} | {pc(h14[new & (r == j)].mean())} | {pc(a.mean() - COST)}（{ts(a - COST):+.2f}） |")
        if j <= 2 and a.mean() > 0 and ts(a) >= 3 and welch(a, old) >= 2 and welch(a, oth) >= 2:
            ok = True
    out += ["", f"- 判決：**{'✅ 有線索（要再驗）' if ok else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
