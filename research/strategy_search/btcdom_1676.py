"""[IDEAS #1676] 假設 H89：加密貨幣「出糧日／月頭定投」效應。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/btcdom_1676.py → BTCDOM_1676.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wkmom_1664 as W  # noqa: E402

OUT = os.path.join(HERE, "BTCDOM_1676.md")
COST = 0.0006
ts = W.ts


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1676：假設 H89 加密貨幣月頭（1–3 號）效應", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線（UTC 日）；D＝1–3 號平均日回報 − 其他日子；只讀研究", "",
           "| 幣 | 期間 | 1–3 號（t） | 其他日子 | D（Welch t） | 最後 3 日 | 4–6 號 | 每月 1–3 號合計扣成本（t） |", "|---|---|---|---|---|---|---|---|"]
    V = {}
    for n, tk in (("比特幣", "BTC-USD"), ("以太幣", "ETH-USD")):
        r = W.daily(tk); dom = r.index.day; eom = (r.index + pd.Timedelta(days=3)).month != r.index.month
        for lab, lo, hi in (("全期", "2014", "2027"), ("2014–2019", "2014", "2020"), ("2020–2026", "2020", "2027"), ("最近 2 年", "2024-11", "2027")):
            m = (r.index >= lo) & (r.index < hi)
            if m.sum() < 400:
                continue
            a, b = r[m & (dom <= 3)], r[m & (dom > 3)]; mm = a.groupby(a.index.to_period("M")).sum() - COST; V[(n, lab)] = (a.mean() - b.mean(), welch(a, b), mm)
            out.append(f"| {n} | {lab} | {pc(a.mean())}（{ts(a):+.2f}） | {pc(b.mean())} | {pc(a.mean() - b.mean())}（{welch(a, b):+.2f}） | {pc(r[m & eom].mean())} | {pc(r[m & (dom >= 4) & (dom <= 6)].mean())} | {pc(mm.mean())}（{ts(mm):+.2f}） |")
    f, a, b, l2, e = V[("比特幣", "全期")], V[("比特幣", "2014–2019")], V[("比特幣", "2020–2026")], V[("比特幣", "最近 2 年")], V[("以太幣", "全期")]
    sup = f[0] > 0 and f[1] >= 3 and a[0] > 0 and b[0] > 0 and e[0] > 0; strg = b[0] >= a[0]; mon = sup and b[2].mean() > 0 and ts(b[2]) >= 2 and l2[2].mean() > 0
    out += ["", f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('❌ 證偽' if f[0] <= 0 else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
