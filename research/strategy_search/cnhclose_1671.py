"""[IDEAS #1671] 假設 H84：在岸人民幣 16:30 收市價之前，離岸人民幣有冇偏強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/cnhclose_1671.py → CNHCLOSE_1671.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "CNHCLOSE_1671.md")
COST = 0.0002


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    s, _ = FX.load("USDCNH"); bj = s.index.tz_convert("Asia/Shanghai"); df = pd.DataFrame({"r": s.values, "h": bj.hour, "d": bj.normalize().tz_localize(None)}); df = df[(df.d >= "2016-01-01") & (df.d <= "2026-10-31") & (df.r.abs() < 0.03) & (df.d.dt.dayofweek < 5)]
    P = df.pivot_table(index="d", columns="h", values="r", aggfunc="first"); W = P[[15, 16]].sum(axis=1, min_count=2).dropna(); R = P[[17, 18]].sum(axis=1, min_count=2).reindex(W.index)
    day = P.sum(axis=1); tr = day.rolling(20).sum().shift(1).reindex(W.index); dep = tr > 0
    out = ["# #1671：假設 H84 在岸人民幣 16:30 收市價之前，離岸人民幣有冇偏強", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy USDCNH 每小時買入價；W＝北京 15–17 點；R＝17–19 點；負數＝人民幣升；單位：點子（0.01%）；{len(W)} 日；只讀研究", "",
           "| 期間 | 日數 | W（t） | R（t） | 貶值壓力日 W（t，日數） | 其他日子 W（t） | 壓力 − 其他（Welch t） | 做空扣成本（t） |", "|---|---|---|---|---|---|---|---|"]
    for lab, lo, hi in (("2016–2026", "2016", "2027"), ("2016–2020", "2016", "2021"), ("2021–2026", "2021", "2027"), ("最近 2 年", "2024-11", "2027")):
        k = (W.index >= lo) & (W.index < hi); w, r = W[k], R[k]; a, b = w[dep[k]], w[~dep[k]]
        out.append(f"| {lab} | {len(w)} | {bp(w.mean())}（{ts(w):+.2f}） | {bp(r.mean())}（{ts(r):+.2f}） | {bp(a.mean())}（{ts(a):+.2f}，{len(a)}） | {bp(b.mean())}（{ts(b):+.2f}） | {bp(a.mean() - b.mean())}（{welch(a, b):+.2f}） | {bp(-w.mean() - COST)}（{ts(-w - COST):+.2f}） |")
    out += ["", "- 逐個鐘（北京時間，點子，t）：" + "、".join(f"{h} 點 {bp(P[h].mean())}（{ts(P[h]):+.1f}）" for h in range(24) if h in P and P[h].count() > 500)]
    a, b, l2 = W[W.index < "2021"], W[W.index >= "2021"], W[W.index >= "2024-11"]; sup = W.mean() < 0 and ts(W) <= -3 and a.mean() < 0 and b.mean() < 0; sig = welch(W[dep], W[~dep]) <= -2; mon = sup and (-W - COST).mean() > 0 and ts(-W - COST) >= 2 and (-l2 - COST).mean() > 0
    out += [f"- 支持 {'✓' if sup else '✗'}；護盤特徵 {'✓' if sig else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('✅ 統計上支持，食唔到' if sup else ('❌ 證偽' if W.mean() >= 0 else '❌ 冇發現'))}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
