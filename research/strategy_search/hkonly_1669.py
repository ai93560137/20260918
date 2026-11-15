"""[IDEAS #1669] 假設 H82：A 股收市之後嗰個鐘（15:00–16:00），港股有冇偏強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hkonly_1669.py → HKONLY_1669.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "HKONLY_1669.md")
COST = 0.0003


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 15 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    s, _ = FX.load("HKGIDXHKD"); hk = s.index.tz_convert("Asia/Hong_Kong"); df = pd.DataFrame({"r": s.values, "h": hk.hour, "d": hk.normalize().tz_localize(None)}); df = df[(df.d >= "2015-01-01") & (df.d <= "2026-10-31") & (df.r.abs() < 0.08) & (df.d.dt.dayofweek < 5)]
    P = df.pivot_table(index="d", columns="h", values="r", aggfunc="first"); P = P.dropna(subset=[9, 10, 11, 13, 14, 15]); sh = PM.series("000001.SS"); c = pd.Series(~P.index.isin(sh.index), index=P.index)
    L = P[15]; O = P[[9, 10, 11, 13, 14]].mean(axis=1); D = L - O; N = P[[h for h in (17, 18, 19, 20, 21, 22, 23) if h in P]].sum(axis=1, min_count=5)
    out = ["# #1669：假設 H82 A 股收市之後嗰個鐘（15:00–16:00），港股有冇偏強", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 恒指 CFD 每小時買入價；{len(P)} 日（內地休市 {int(c.sum())} 日）；單位：點子（0.01%）；只讀研究", "",
           "| 日子 | 期間 | 日數 | L：15–16 點（t） | O：其他五個鐘平均（t） | L − O（t） | 夜期 17–24 點（t） |", "|---|---|---|---|---|---|---|"]
    for lab, m in (("平日（內地開市）", ~c), ("內地休市日", c)):
        for pl, lo, hi in (("2015–2026", "2015", "2027"), ("2015–2020", "2015", "2021"), ("2021–2026", "2021", "2027"), ("最近 2 年", "2024-11", "2027")):
            k = m & (P.index >= lo) & (P.index < hi)
            if k.sum() < 16:
                continue
            out.append(f"| {lab} | {pl} | {int(k.sum())} | {bp(L[k].mean())}（{ts(L[k]):+.2f}） | {bp(O[k].mean())}（{ts(O[k]):+.2f}） | {bp(D[k].mean())}（{ts(D[k]):+.2f}） | {bp(N[k].mean())}（{ts(N[k]):+.2f}） |")
    out += ["", "- 平日逐個鐘平均（點子，t）：" + "、".join(f"{h} 點 {bp(P[h][~c].mean())}（{ts(P[h][~c]):+.1f}）" for h in (9, 10, 11, 13, 14, 15, 16) if h in P)]
    n = ~c; a, b, l2 = L[n & (P.index < "2021")], L[n & (P.index >= "2021")], L[n & (P.index >= "2024-11")]; sup = L[n].mean() > 0 and ts(L[n]) >= 3 and D[n].mean() > 0 and ts(D[n]) >= 2.5 and a.mean() > 0 and b.mean() > 0; mon = sup and (L[n] - COST).mean() > 0 and ts(L[n] - COST) >= 2 and (l2 - COST).mean() > 0
    out += [f"- 支持 {'✓' if sup else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('✅ 統計上支持' if sup else ('❌ 證偽' if L[n].mean() <= 0 else '❌ 冇發現'))}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
