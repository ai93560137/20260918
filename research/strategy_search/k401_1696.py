"""[IDEAS #1696] 假設 H109：美國 401(k) 月頭供款——每月頭三個交易日美股最後一個鐘偏強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/k401_1696.py → K401_1696.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import localfix_1587 as LF  # noqa: E402
import premia_1453 as PM    # noqa: E402

OUT = os.path.join(HERE, "K401_1696.md")
COST = 0.00012


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    sp = PM.series("^GSPC"); bd = sp.index[(sp.index >= "2012-01-01") & (sp.index <= "2026-10-31")]; k = pd.Series(bd, index=bd).groupby(bd.to_period("M")).cumcount(); kr = pd.Series(bd[::-1], index=bd[::-1]).groupby(bd[::-1].to_period("M")).cumcount()
    out = ["# #1696：假設 H109 美國 401(k) 月頭供款——頭三個交易日美股最後一個鐘", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；L＝紐約 15–16 點；單位：點子；只讀研究", "",
           "| 指數 | 期間 | 月頭日數 | 月頭日 L（t） | 其他日子 L | 差距（Welch t） | 月尾最後 3 日 L | 月頭日 14–15 點 | 月頭日扣成本（t） |", "|---|---|---|---|---|---|---|---|---|"]
    V = {}
    for n, sym in (("標普 CFD", "USA500IDXUSD"), ("納指 CFD", "USATECHIDXUSD")):
        w = LF.win(sym, "America/New_York", (15,)).reindex(bd).dropna(); w14 = LF.win(sym, "America/New_York", (14,)).reindex(w.index); ms = k.reindex(w.index) < 3; me = kr.reindex(w.index) < 3; V[n] = (w, ms)
        for lab, lo, hi in (("2012–2026", "2012", "2027"), ("2012–2018", "2012", "2019"), ("2019–2026", "2019", "2027"), ("最近 3 年", "2023-11", "2027")):
            m = (w.index >= lo) & (w.index < hi); a, b = w[m & ms], w[m & ~ms]
            out.append(f"| {n} | {lab} | {len(a)} | {bp(a.mean())}（{ts(a):+.2f}） | {bp(b.mean())} | {bp(a.mean() - b.mean())}（{welch(a, b):+.2f}） | {bp(w[m & me].mean())} | {bp(w14[m & ms].mean())} | {bp(a.mean() - COST)}（{ts(a - COST):+.2f}） |")
    w, ms = V["標普 CFD"]; d = lambda lo, hi: w[ms & (w.index >= lo) & (w.index < hi)].mean() - w[~ms & (w.index >= lo) & (w.index < hi)].mean()  # noqa: E731
    wq, mq = V["納指 CFD"]; sup = welch(w[ms], w[~ms]) >= 3 and d("2012", "2019") > 0 and d("2019", "2027") > 0 and wq[mq].mean() > wq[~mq].mean(); strg = d("2019", "2027") >= d("2012", "2019"); a = w[ms] - COST; mon = sup and a.mean() > 0 and ts(a) >= 2 and a[a.index >= "2023-11"].mean() > 0
    out += ["", f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現' if mon else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
