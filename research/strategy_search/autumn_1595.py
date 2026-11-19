"""[IDEAS #1595] 假設 H27：黃金秋季效應（9 月、11 月）發表之後樣本外。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/autumn_1595.py → AUTUMN_1595.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "AUTUMN_1595.md")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


def monthly(tk):
    s = PM.series(tk); m = s.resample("ME").last().pct_change().dropna(); return m[m.index <= "2026-10-31"]


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    out = ["# #1595：假設 H27 黃金秋季效應（9 月、11 月）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 期貨近月月回報；只讀研究", "", "| 資產／期間 | 9、11 月平均（個數） | 其他月份平均 | 差距（Welch t） |", "|---|---|---|---|"]
    res = {}
    for lab, tk in (("黃金", "GC=F"), ("白銀（描述）", "SI=F")):
        m = monthly(tk)
        for nm, x in (("重現 –2012", m[m.index < "2013-01-01"]), ("樣本外 2013–2026", m[m.index >= "2013-01-01"])):
            a, b = x[x.index.month.isin([9, 11])], x[~x.index.month.isin([9, 11])]; res[(lab, nm)] = (a, b)
            out.append(f"| {lab} {nm}（{x.index[0]:%Y-%m} 起） | {pc(a.mean())}（{len(a)}） | {pc(b.mean())} | {pc(a.mean() - b.mean())}（t {welch(a, b):+.2f}） |")
    a, b = res[("黃金", "樣本外 2013–2026")]; d = a.mean() - b.mean(); t = welch(a, b); v = "✅ 支持" if (d > 0 and t >= 2) else ("❌ 證偽" if d <= 0 else "未能判斷"); n = a - 0.0005
    m = monthly("GC=F"); o = m[m.index >= "2013-01-01"]
    out += ["", f"- 判決（黃金樣本外）：**{v}**", f"- 只喺 9、11 月做多黃金，扣 0.05%：每次 {pc(n.mean())}（t {ts(n):+.2f}）→ **{'✅ 合格' if (n.mean() > 0 and ts(n) >= 2) else '❌ 唔合格'}**",
            "- 黃金樣本外逐月平均：" + "、".join(f"{k} 月 {pc(x.mean())}" for k, x in o.groupby(o.index.month)), "- 黃金樣本外 9 月逐年：" + "、".join(f"{i.year} {pc(x)}" for i, x in a[a.index.month == 9].items()),
            "- 黃金樣本外 11 月逐年：" + "、".join(f"{i.year} {pc(x)}" for i, x in a[a.index.month == 11].items()), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
