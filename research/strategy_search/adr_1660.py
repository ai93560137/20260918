"""[IDEAS #1660] 假設 H73：內地休市日，美國上市中概 ETF 喺美國時段有冇同樣偏強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/adr_1660.py → ADR_1660.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR  # noqa: E402
import premia_1453 as PM    # noqa: E402

OUT = os.path.join(HERE, "ADR_1660.md")
COST = 0.0005


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 15 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh = PM.series("000001.SS"); hk = PM.series("^HSI")
    out = ["# #1660：假設 H73 內地休市日，美國上市中概 ETF 喺美國時段", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線開市／收市；I＝收市 ÷ 開市 − 1；休市日＝上證冇開市而美股開市嘅平日；只讀研究", "",
           "| ETF | 期間 | 休市日數 | 休市日 I（t） | 其他日子 I | 差距（Welch t） | 休市日隔夜（t） | 香港都休市：I（t，日數） | 香港開市：I（t，日數） |", "|---|---|---|---|---|---|---|---|---|"]
    V = {}
    for tk in ("FXI", "PGJ", "KWEB"):
        E = HR.yahoo_ohlcv(tk); E["i"] = E.c / E.o - 1; E["on"] = E.o / E.c.shift(1) - 1; E = E.dropna(); E = E[(E.index >= "2004-10-01") & (E.index <= "2026-10-31") & (E.index.dayofweek < 5) & (E.i.abs() < 0.15) & (E.o != E.c)]
        E["c_"] = ~E.index.isin(sh.index); E["hk"] = E.index.isin(hk.index); V[tk] = E
        for lab, lo, hi in (("全期", "2004", "2027"), ("2004–2014", "2004", "2015"), ("2015–2026", "2015", "2027"), ("最近 5 年", "2021-11", "2027")):
            q = E[(E.index >= lo) & (E.index < hi)]
            if q.c_.sum() < 15:
                continue
            a, b = q.i[q.c_], q.i[~q.c_]; x, y = q.i[q.c_ & ~q.hk], q.i[q.c_ & q.hk]
            out.append(f"| {tk} | {lab} | {len(a)} | {pc(a.mean())}（{ts(a):+.2f}） | {pc(b.mean())} | {pc(a.mean() - b.mean())}（{welch(a, b):+.2f}） | {pc(q.on[q.c_].mean())}（{ts(q.on[q.c_]):+.2f}） | {pc(x.mean())}（{ts(x):+.2f}，{len(x)}） | {pc(y.mean())}（{ts(y):+.2f}，{len(y)}） |")
    E = V["FXI"]; d = lambda q: q.i[q.c_].mean() - q.i[~q.c_].mean()  # noqa: E731
    a, b = E[E.index < "2015"], E[E.index >= "2015"]; P = V["PGJ"]; sup = welch(E.i[E.c_], E.i[~E.c_]) >= 3 and d(a) > 0 and d(b) > 0 and d(P) > 0; strg = d(b) >= d(a); n = E.i[E.c_] - COST; n5 = n[n.index >= "2021-11-01"]; mon = sup and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0
    out += ["", f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}（FXI 休市日 I 扣成本 {pc(n.mean())}，t {ts(n):+.2f}；最近 5 年 {pc(n5.mean())}）",
            f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and mon) else ('✅ 統計上支持' if sup else ('❌ 證偽' if d(E) <= 0 else '❌ 冇發現／未能判斷'))}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
