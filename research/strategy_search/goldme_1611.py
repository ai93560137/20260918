"""[IDEAS #1611] 月尾最後 3 個交易日：黃金有冇跟美債一齊升。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/goldme_1611.py → GOLDME_1611.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_1598 as B0      # noqa: E402
import bondext_px_1599 as BX   # noqa: E402

OUT = os.path.join(HERE, "GOLDME_1611.md")
ts, welch = BX.ts, BX.welch


def fredparts(i):
    s = B0.fred(i); r = s.pct_change().dropna(); r = r[r.index >= "2006-01-01"]; m = pd.Series(r.index.to_period("M"), index=r.index); rk = m.groupby(m).cumcount(ascending=False); inw = rk <= 2; return r, inw, r[inw].groupby(m[inw]).sum()


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1611：月尾最後 3 個交易日——黃金有冇跟美債一齊升", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線（期貨日期已用 yfix 修正）；只讀研究", "",
           "| 資產 | 月數 | 窗口 3 日回報（t） | 2009 之前 | 2009 之後（t） | 最近 10 年（t） | 窗口日均 − 其他日均（Welch t） |", "|---|---|---|---|---|---|---|"]
    res = {}
    for lab, src in (("**黃金 GC=F（主檢驗）**", "GC=F"), ("白銀 SI=F（描述）", "SI=F"), ("標普 ^GSPC（描述）", "^GSPC"), ("美元指數 DTWEXBGS（描述，2006 起）", "fred:DTWEXBGS")):
        r, inw, w = fredparts(src[5:]) if src.startswith("fred:") else BX.parts(src); w = w[w.index <= "2026-10"]; w1, w2, w10 = w[w.index < "2009-01"], w[w.index >= "2009-01"], w[w.index >= "2016-11"]; res[lab] = (r, inw, w, w2, w10)
        out.append(f"| {lab} | {len(w)} | {pc(w.mean())}（t {ts(w):+.2f}） | " + (pc(w1.mean()) if len(w1) > 10 else "—") + f" | {pc(w2.mean())}（t {ts(w2):+.2f}） | {pc(w10.mean())}（t {ts(w10):+.2f}） | {pc(r[inw].mean() - r[~inw].mean())}（t {welch(r[inw], r[~inw]):+.2f}） |")
    r, inw, w, w2, w10 = res["**黃金 GC=F（主檢驗）**"]; tw = welch(r[inw], r[~inw]); ok = w.mean() > 0 and ts(w) >= 2.5 and w2.mean() > 0 and w10.mean() >= w.mean() / 2 and tw >= 2
    v = "✅ 支持" if ok else ("❌ 證偽" if w.mean() <= 0 else "未能判斷"); n = w - 0.0003; n5 = n[n.index >= "2021-11"]
    out += ["", f"- 判決（黃金）：**{v}**", f"- 扣 0.03%：每次 {pc(n.mean())}（t {ts(n):+.2f}）；最近 5 年 {pc(n5.mean())}（t {ts(n5):+.2f}） → **{'✅ 合格' if (ok and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0) else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
