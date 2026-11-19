"""[IDEAS #1612] 月尾最後 3 個交易日：USDJPY 有冇跟美債孳息一齊跌。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/jpyme_1612.py → JPYME_1612.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_1598 as B0  # noqa: E402

OUT = os.path.join(HERE, "JPYME_1612.md")


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 else float("nan")


def parts(i):
    s = B0.fred(i); r = np.log(s).diff().dropna(); r = r[r.index >= "1990-01-01"]; m = pd.Series(r.index.to_period("M"), index=r.index); rk = m.groupby(m).cumcount(ascending=False); inw = rk <= 2; return r[inw].groupby(m[inw]).sum()


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1612：月尾最後 3 個交易日——USDJPY 有冇跟住跌", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED 紐約中午價 1990-01–2026-10；只讀研究", "", "| 貨幣對 | 月數 | 窗口 3 日（t） | 1990–2008（t） | 2009–2026（t） | 最近 10 年（t） |", "|---|---|---|---|---|---|"]
    R = {}
    for lab, i in (("**USDJPY（主檢驗）**", "DEXJPUS"), ("EURUSD（描述，1999 起）", "DEXUSEU"), ("USDCHF（描述）", "DEXSZUS"), ("USDCAD（描述）", "DEXCAUS")):
        w = parts(i); a, b, c = w[w.index < "2009-01"], w[w.index >= "2009-01"], w[w.index >= "2016-11"]; R[lab] = (w, a, b, c)
        out.append(f"| {lab} | {len(w)} | {pc(w.mean())}（t {ts(w):+.2f}） | {pc(a.mean())}（t {ts(a):+.2f}） | {pc(b.mean())}（t {ts(b):+.2f}） | {pc(c.mean())}（t {ts(c):+.2f}） |")
    w, a, b, c = R["**USDJPY（主檢驗）**"]; ok = w.mean() < 0 and ts(w) <= -2.5 and a.mean() < 0 and b.mean() < 0 and c.mean() <= w.mean() / 2; v = "✅ 支持" if ok else ("❌ 證偽" if w.mean() >= 0 else "未能判斷")
    n = -w - 0.0001; n5 = n[n.index >= "2021-11"]
    out += ["", f"- 判決：**{v}**", f"- 做空 USDJPY 扣 0.01%：每次 {pc(n.mean())}（t {ts(n):+.2f}）；最近 5 年 {pc(n5.mean())}（t {ts(n5):+.2f}） → **{'✅ 合格' if (ok and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0) else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
