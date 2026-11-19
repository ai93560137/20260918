"""[IDEAS #1649] 假設 H62：香港休市而內地開市嘅日子，A 股表現（#1636 嘅鏡像）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/ashare_1649.py → ASHARE_1649.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "ASHARE_1649.md")


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    hk = PM.series("^HSI"); res = {}
    out = ["# #1649：假設 H62 香港休市而內地開市嘅日子，A 股表現（#1636 嘅鏡像）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線 2000-01–2026-10；香港休市日＝該指數開市而 ^HSI 冇開市嘅平日", "",
           "| 指數 | 期間 | 香港休市日數 | 休市日平均（t） | 其他日子 | 差距（Welch t） |", "|---|---|---|---|---|---|"]
    for nm, tk in (("上證綜指", "000001.SS"), ("深證成指（描述）", "399001.SZ")):
        r = PM.series(tk).pct_change().dropna(); r = r[(r.index >= "2000-01-01") & (r.index <= "2026-10-31") & (r.abs() < 0.15)]; c = pd.Series(~r.index.isin(hk.index), index=r.index)
        for lab, a, b in (("2000–2026", "2000-01-01", "2026-10-31"), ("2000–2012", "2000-01-01", "2012-12-31"), ("2013–2026", "2013-01-01", "2026-10-31")):
            x = r[(r.index >= a) & (r.index <= b)]; cc = c[x.index]; res[(nm, lab)] = (x[cc].mean() - x[~cc].mean(), welch(x[cc], x[~cc]), x[cc].mean())
            out.append(f"| {nm} | {lab} | {int(cc.sum())} | {100 * x[cc].mean():+.3f}%（{ts(x[cc]):+.2f}） | {100 * x[~cc].mean():+.3f}% | {100 * res[(nm, lab)][0]:+.3f}%（{res[(nm, lab)][1]:+.2f}） |")
    d, t, _ = res[("上證綜指", "2000–2026")]; ok = d > 0 and t >= 2 and res[("上證綜指", "2000–2012")][2] > 0 and res[("上證綜指", "2013–2026")][2] > 0
    out += ["", f"- 判決：**{'支持對稱' if ok else ('唔對稱' if (d <= 0 or abs(t) < 1) else '未能判斷')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
