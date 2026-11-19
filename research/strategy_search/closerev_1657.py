"""[IDEAS #1657] 假設 H70：美股最後一個鐘嘅升跌，隔夜反轉。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/closerev_1657.py → CLOSEREV_1657.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "CLOSEREV_1657.md")
COST, THR = 0.0002, 0.002


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def pairs(sym):
    x = SC.load(sym); ny = x.index.tz_convert("America/New_York"); df = pd.DataFrame({"r": x.values, "h": ny.hour, "d": ny.normalize().tz_localize(None), "dow": ny.dayofweek})
    L = df[(df.h == 15) & (df.dow < 5)].set_index("d").r; L = L[~L.index.duplicated()]
    # 隔夜段：紐約 16:00 起至下一個有 15 點鐘棒嘅交易日 09:00 前
    days = L.index; sess = pd.Series(np.where(df.h >= 16, df.d.values, (df.d - pd.Timedelta(days=1)).values), index=df.index)   # 16 點後歸當日；09 點前歸前一日
    m = (df.h >= 16) | (df.h < 9); g = df[m].copy(); g["s"] = pd.to_datetime(sess[m].values); pos = np.searchsorted(days.values, g.s.values, side="right") - 1; g = g[pos >= 0]; g["k"] = days.values[pos[pos >= 0]]
    N = g.groupby("k").r.sum(); c = g.groupby("k").r.count(); N = N[c >= 8]
    J = pd.concat([L.rename("L"), N.rename("N")], axis=1).dropna(); return J[(J.L.abs() < 0.05) & (J.N.abs() < 0.08) & (J.index <= "2026-10-31")]


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1657：假設 H70 美股最後一個鐘嘅升跌，隔夜反轉", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；L＝紐約 15–16 點；N＝16 點至翌交易日 09 點棒內回報合計；策略＝−sign(L)×N，只做 |L| ≥ {100 * THR:.1f}%；成本 {100 * COST:.2f}%；只讀研究", "",
           "| 目標 | 期間 | 交易日數 | 反轉回報（t） | 勝率 | 扣成本（t） | L 升後 N／L 跌後 N | 全部日子反轉（t） |", "|---|---|---|---|---|---|---|---|"]
    V = {}
    for n, sym in (("標普 CFD", "USA500IDXUSD"), ("納指 CFD", "USATECHIDXUSD")):
        J = pairs(sym); J["x"] = -np.sign(J.L) * J.N; V[n] = J
        for lab, lo, hi in (("2012–2026", "2012", "2027"), ("2012–2018", "2012", "2019"), ("2019–2026", "2019", "2027"), ("最近 2 年", "2024-11", "2027")):
            a = J[(J.index >= lo) & (J.index < hi)]; q = a[a.L.abs() >= THR]
            out.append(f"| {n} | {lab} | {len(q)} | {pc(q.x.mean())}（{ts(q.x):+.2f}） | {100 * (q.x > 0).mean():.0f}% | {pc(q.x.mean() - COST)}（{ts(q.x - COST):+.2f}） | {pc(q.N[q.L > 0].mean())}／{pc(q.N[q.L < 0].mean())} | {pc(a.x.mean())}（{ts(a.x):+.2f}） |")
    f = lambda n, lo, hi: (lambda J: J[(J.index >= lo) & (J.index < hi) & (J.L.abs() >= THR)].x)(V[n])  # noqa: E731
    al, a, b, l2, nq = f("標普 CFD", "2012", "2027"), f("標普 CFD", "2012", "2019"), f("標普 CFD", "2019", "2027"), f("標普 CFD", "2024-11", "2027"), f("納指 CFD", "2012", "2027")
    sup = al.mean() > 0 and ts(al) >= 3 and a.mean() > 0 and b.mean() > 0 and nq.mean() > 0; strg = b.mean() >= a.mean(); mon = sup and (al - COST).mean() > 0 and ts(al - COST) >= 2 and (l2 - COST).mean() > 0
    out += ["", f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and mon) else ('❌ 證偽' if al.mean() <= 0 else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
