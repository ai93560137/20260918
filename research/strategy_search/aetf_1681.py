"""[IDEAS #1681] 假設 H94：內地休市日，香港上市嘅 A 股 ETF 點走。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/aetf_1681.py → AETF_1681.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fund_1638 as F       # noqa: E402
import hkreopen_1658 as HR  # noqa: E402
import premia_1453 as PM    # noqa: E402

OUT = os.path.join(HERE, "AETF_1681.md")
COST = 0.0012
ts = F.ts


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh = PM.series("000001.SS"); hsi = PM.series("^HSI").pct_change()
    out = ["# #1681：假設 H94 內地休市日，香港上市嘅 A 股 ETF", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線收市價；休市日＝上證冇開市而該 ETF 有成交嘅平日；只讀研究", "",
           "| ETF | 期間 | 休市日數 | 休市日（t） | 其他日子 | 差距（Welch t） | 重開第一日（t） | ETF − 恒指（休市日，t） | 每段扣 0.12%（t，段數） |", "|---|---|---|---|---|---|---|---|---|"]
    V = {}
    for tk in ("2823.HK", "2822.HK", "3188.HK"):
        c0 = HR.yahoo_ohlcv(tk); c0 = c0[c0.v > 0].c; r = c0.pct_change().dropna(); r = r[(r.index <= "2026-10-31") & (r.index.dayofweek < 5) & (r.abs() < 0.2)]; c = pd.Series(~r.index.isin(sh.index), index=r.index); ro = (~c) & c.shift(1, fill_value=False)
        g = (c != c.shift()).cumsum(); runs = pd.Series({x.index[-1]: float((1 + x).prod() - 1) for _, x in r.groupby(g) if c[x.index[0]]}) - COST; V[tk] = (r, c, ro, runs)
        for lab, lo, hi in (("全期", "2004", "2027"), ("2005–2014", "2005", "2015"), ("2015–2026", "2015", "2027"), ("最近 10 年", "2016-11", "2027")):
            m = (r.index >= lo) & (r.index < hi)
            if (m & c).sum() < 20:
                continue
            a, b = r[m & c], r[m & ~c]; d = (r - hsi.reindex(r.index))[m & c].dropna(); q = runs[(runs.index >= lo) & (runs.index < hi)]
            out.append(f"| {tk} | {lab} | {len(a)} | {pc(a.mean())}（{ts(a):+.2f}） | {pc(b.mean())} | {pc(a.mean() - b.mean())}（{welch(a, b):+.2f}） | {pc(r[m & ro].mean())}（{ts(r[m & ro]):+.2f}） | {pc(d.mean())}（{ts(d):+.2f}） | {pc(q.mean())}（{ts(q):+.2f}，{len(q)}） |")
    r, c, ro, runs = V["2823.HK"]; dd = lambda lo, hi: r[c & (r.index >= lo) & (r.index < hi)].mean() - r[~c & (r.index >= lo) & (r.index < hi)].mean()  # noqa: E731
    sup = welch(r[c], r[~c]) >= 3 and dd("2005", "2015") > 0 and dd("2015", "2027") > 0 and all(V[t][0][V[t][1]].mean() > V[t][0][~V[t][1]].mean() for t in ("2822.HK", "3188.HK")); rev = r[ro].mean() < 0 and ts(r[ro]) <= -2; keep = dd("2015", "2027") >= 0.75 * dd("2005", "2015")
    mon = runs.mean() > 0 and ts(runs) >= 2.5 and runs[runs.index >= "2016-11"].mean() > 0
    out += ["", f"- 支持 {'✓' if sup else '✗'}；重開回吐 {'✓' if rev else '✗'}；冇減弱 {'✓' if keep else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and mon) else ('✅ 統計上支持' if sup else ('❌ 證偽' if dd('2004', '2027') <= 0 else '❌ 冇發現／未能判斷'))}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
