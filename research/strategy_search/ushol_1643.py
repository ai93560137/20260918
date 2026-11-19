"""[IDEAS #1643] 假設 H56：美國休市嗰日，其他國家股市偏升（「主導市場放假」效應），2013 之後樣本外。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/ushol_1643.py → USHOL_1643.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "USHOL_1643.md")
IDX = [("^GDAXI", "歐"), ("^FTSE", "歐"), ("^FCHI", "歐"), ("^SSMI", "歐"), ("^AEX", "歐"), ("^IBEX", "歐"), ("^STOXX50E", "歐"), ("^GSPTSE", "美"), ("^MXX", "美"), ("^BVSP", "美")]
COST = 0.0003


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    us = PM.series("^GSPC"); H, N, RO, rows = {}, {}, {}, []
    for tk, reg in IDX:
        r = PM.series(tk).pct_change().dropna(); r = r[(r.index >= "1990-01-01") & (r.index <= "2026-10-31") & (r.abs() < 0.2) & (r.index.dayofweek < 5)]; c = pd.Series(~r.index.isin(us.index), index=r.index); ro = c.shift(1).fillna(False) & ~c
        H[tk] = r[c]; N[tk] = r[~c]; RO[tk] = r[ro]; a2 = r[c & (r.index >= "2013-01-01")]; b2 = r[~c & (r.index >= "2013-01-01")]; rows.append((tk, reg, len(r[c]), r[c].mean(), ts(r[c]), len(a2), a2.mean(), ts(a2), a2.mean() - b2.mean(), r[ro].mean()))
    HP = pd.DataFrame(H).mean(axis=1).dropna().sort_index(); NP = pd.DataFrame(N).mean(axis=1).dropna().sort_index(); RP = pd.DataFrame(RO).mean(axis=1).dropna()
    P = lambda s, a, b: s[(s.index >= a) & (s.index <= b)]; h1, n1, h2, n2 = P(HP, "1990-01-01", "2012-12-31"), P(NP, "1990-01-01", "2012-12-31"), P(HP, "2013-01-01", "2026-10-31"), P(NP, "2013-01-01", "2026-10-31")  # noqa: E731
    d1, d2 = h1.mean() - n1.mean(), h2.mean() - n2.mean(); tw = welch(h2, n2); npos = sum(1 for r_ in rows if r_[8] > 0); sup = d2 > 0 and tw >= 2.5 and npos >= 8; keep = d2 >= 0.75 * d1; n = h2 - COST; mon = sup and n.mean() > 0 and ts(n) >= 2
    out = ["# #1643：假設 H56 美國休市嗰日，其他國家股市偏升（2013 之後樣本外）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 指數日線；美國休市日＝該指數有開市而 ^GSPC 冇開市嘅平日；按日期聚類；只讀研究", "",
           "| 期間 | 美國休市日數 | 休市日平均（t） | 其他日子 | 差距（Welch t） |", "|---|---|---|---|---|", f"| 1990–2012 | {len(h1)} | {pc(h1.mean())}（{ts(h1):+.2f}） | {pc(n1.mean())} | {pc(d1)}（{welch(h1, n1):+.2f}） |", f"| **2013–2026** | {len(h2)} | {pc(h2.mean())}（{ts(h2):+.2f}） | {pc(n2.mean())} | {pc(d2)}（{tw:+.2f}） |",
           f"| 其中 2020–2026 | {len(P(HP, '2020-01-01', '2026-10-31'))} | {pc(P(HP, '2020-01-01', '2026-10-31').mean())}（{ts(P(HP, '2020-01-01', '2026-10-31')):+.2f}） | | |", "",
           f"- 各自為正（2013 後差距）{npos}／10；支持 {'✓' if sup else '✗'}；冇減弱 {'✓' if keep else '✗'}（比例 {d2 / d1:.2f}）；賺錢 {'✓' if mon else '✗'}（扣 0.03%：{pc(n.mean())}，t {ts(n):+.2f}）；美國重開第一日 {pc(P(RP, '2013-01-01', '2026-10-31').mean())}（t {ts(P(RP, '2013-01-01', '2026-10-31')):+.2f}）",
           f"- 判決：**{'✅ 有發現' if (sup and keep and mon) else ('部分支持' if sup else ('❌ 證偽' if d2 <= 0 else '未能判斷'))}**", "", "| 指數 | 全期休市日數 | 全期休市日平均（t） | 2013 後日數 | 2013 後平均（t） | 2013 後差距 | 重開第一日（全期） |", "|---|---|---|---|---|---|---|"]
    for tk, reg, k, m, t, k2, m2, t2, dd, rm in rows:
        out.append(f"| {tk}（{reg}） | {k} | {pc(m)}（{t:+.2f}） | {k2} | {pc(m2)}（{t2:+.2f}） | {pc(dd)} | {pc(rm)} |")
    out += [""]; open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
