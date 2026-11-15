"""[IDEAS #1706] 假設 H119：澳洲強制退休金每季供款截止日——澳元同澳股。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/super_1706.py → SUPER_1706.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "SUPER_1706.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def windows(tk):
    s = PM.series(tk); s = s[(s.index >= "2004-01-01") & (s.index <= "2026-06-30")]; out = {}
    for p in pd.period_range("2004-01", "2026-05", freq="M"):
        a = s.index.searchsorted(pd.Timestamp(p.year, p.month, 26), side="left"); nm = (p + 1).to_timestamp(); b = s.index.searchsorted(nm, side="left") + 1
        if a < len(s) and b < len(s) and s.index[a].month == p.month:
            out[p] = s.iloc[b] / s.iloc[a] - 1
    return pd.Series(out)


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1706：假設 H119 澳洲強制退休金每季供款截止日（1、4、7、10 月 28 號）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線 2004-01–2026-06；窗口＝26 號收市 → 翌月第 2 個交易日收市；處理組＝1／4／7／10 月，對照組＝其他月份；只讀研究", "",
           "| 品種 | 期間 | 處理組（t，次數） | 對照組（t，次數） | 差距（Welch t） |", "|---|---|---|---|---|"]
    R = {}
    for n, tk in (("AUDUSD", "AUDUSD=X"), ("澳洲 200", "^AXJO"), ("標普（對照）", "^GSPC")):
        w = windows(tk); q = pd.Series(w.index.month.isin([1, 4, 7, 10]), index=w.index)
        for lab, lo, hi in (("2004–2026", "2004", "2027"), ("2004–2014", "2004", "2015"), ("2015–2026", "2015", "2027")):
            m = (w.index >= lo) & (w.index < hi); a, b = w[m & q], w[m & ~q]; R[(n, lab)] = (a.mean() - b.mean(), welch(a, b))
            out.append(f"| {n} | {lab} | {pc(a.mean())}（{ts(a):+.2f}，{len(a)}） | {pc(b.mean())}（{ts(b):+.2f}，{len(b)}） | {pc(a.mean() - b.mean())}（{welch(a, b):+.2f}） |")
    fx = R[("AUDUSD", "2004–2026")][1] <= -2.5 and R[("AUDUSD", "2004–2014")][0] < 0 and R[("AUDUSD", "2015–2026")][0] < 0; eq = R[("澳洲 200", "2004–2026")][1] >= 2.5 and R[("澳洲 200", "2004–2014")][0] > 0 and R[("澳洲 200", "2015–2026")][0] > 0
    out += ["", f"- 支持：澳元 {'✓' if fx else '✗'}；澳股 {'✓' if eq else '✗'}", f"- 判決：**{'✅ 有線索（要再驗）' if (fx or eq) else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
