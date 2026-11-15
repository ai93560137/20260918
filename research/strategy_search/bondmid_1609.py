"""[IDEAS #1609] 月中（15 號）派息日有冇同月尾一樣嘅孳息下跌。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/bondmid_1609.py → BONDMID_1609.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_1598 as B0  # noqa: E402

OUT = os.path.join(HERE, "BONDMID_1609.md")


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def mid(i):
    dy = B0.fred(i).diff().dropna(); dy = dy[dy.index >= "1990-01-01"]; out = {}
    for m, x in dy.groupby(dy.index.to_period("M")):
        k = np.searchsorted(x.index.day.values, 15)
        if 2 <= k < len(x):
            out[m] = x.iloc[k - 2:k + 1].sum()
    return pd.Series(out)


def main():
    b = lambda x: f"{100 * x:+.2f} 基點"  # noqa: E731
    out = ["# #1609：月中（15 號）派息日有冇同樣效應", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED 孳息 1990-01–2026-10；月中窗口＝15 號或之後第一個交易日連之前兩日；只讀研究", "",
           "| 年期 | 月中窗口（t） | 月尾窗口（t） | 月尾 − 月中 Welch t | 月中：2、5、8、11 月 | 月中：其他月份 |", "|---|---|---|---|---|---|"]
    R = {}
    for i in ("DGS5", "DGS10", "DGS30"):
        m = mid(i); e = B0.parts(i)[2]; q = m[m.index.month.isin((2, 5, 8, 11))]; o = m[~m.index.month.isin((2, 5, 8, 11))]; R[i] = (m, e)
        out.append(f"| {i[3:]} 年 | {b(m.mean())}（t {ts(m):+.2f}） | {b(e.mean())}（t {ts(e):+.2f}） | {welch(e, m):+.2f} | {b(q.mean())}（t {ts(q):+.2f}） | {b(o.mean())}（t {ts(o):+.2f}） |")
    m, e = R["DGS10"]; tw = welch(e, m); v = "再投資機制有份" if (m.mean() < 0 and ts(m) <= -2) else ("只係月尾" if (m.mean() >= e.mean() / 4 and tw <= -2) else "未能判斷")
    out += ["", f"- 判決（10 年期）：**{v}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
