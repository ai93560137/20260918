"""[IDEAS #1695] 假設 H108：德國 ETF 定投計劃執行日（每月 1 號同 15 號）下午歐元兌美元／美股。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/sparplan_1695.py → SPARPLAN_1695.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import localfix_1587 as LF  # noqa: E402

OUT = os.path.join(HERE, "SPARPLAN_1695.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def exec_days(idx):
    out = {}
    for p in pd.period_range("2016-01", "2026-10", freq="M"):
        for dom in (1, 15):
            d = pd.Timestamp(p.year, p.month, dom)
            while d.dayofweek >= 5:
                d += pd.Timedelta(days=1)
            out[d] = dom
    return pd.Series(out)


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    X = {"EURUSD 14–16 點": LF.win("EURUSD", "Europe/London", (14, 15)), "EURUSD 12–14 點": LF.win("EURUSD", "Europe/London", (12, 13)), "標普 CFD 14–16 點": LF.win("USA500IDXUSD", "Europe/London", (14, 15)), "標普 CFD 12–14 點": LF.win("USA500IDXUSD", "Europe/London", (12, 13))}
    ed = exec_days(None)
    out = ["# #1695：假設 H108 德國 ETF 定投計劃執行日（每月 1 號同 15 號）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；倫敦時間；執行日遇週末順延；單位：點子；只讀研究", "",
           "| 序列 | 2016–2020 執行日（t，次數） | 2021 起執行日（t，次數） | 2021 起其他日子 | 對比之前（Welch t） | 對比其他日子（Welch t） | 2021–2023／2024–2026 | 只計 1 號／只計 15 號（2021 起） |", "|---|---|---|---|---|---|---|---|"]
    R = {}
    for n, w in X.items():
        w = w[w.index >= "2016-01-01"]; e = w.index.isin(ed.index); new = w.index >= "2021-01-01"; a, old, oth = w[e & new], w[e & ~new], w[~e & new]; dom = ed.reindex(w.index); R[n] = (a.mean(), ts(a), welch(a, old), welch(a, oth))
        out.append(f"| {n} | {bp(old.mean())}（{ts(old):+.2f}，{len(old)}） | {bp(a.mean())}（{ts(a):+.2f}，{len(a)}） | {bp(oth.mean())} | {welch(a, old):+.2f} | {welch(a, oth):+.2f} | {bp(a[a.index < '2024'].mean())}／{bp(a[a.index >= '2024'].mean())} | {bp(w[new & (dom == 1)].mean())}／{bp(w[new & (dom == 15)].mean())} |")
    e, s = R["EURUSD 14–16 點"], R["標普 CFD 14–16 點"]; ok = (e[0] < 0 and e[1] <= -2.5 and e[2] <= -2 and e[3] <= -2) or (s[0] > 0 and s[1] >= 2.5 and s[2] >= 2 and s[3] >= 2)
    out += ["", f"- 判決：**{'✅ 有線索（要再驗）' if ok else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
