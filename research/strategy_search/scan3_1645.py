"""[IDEAS #1645] 假設 H58：亞洲／英國股指 CFD 全日時段規律——2016–2021 搵、2022–2026 驗。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/scan3_1645.py → SCAN3_1645.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402
import scan_1597 as SC    # noqa: E402

OUT = os.path.join(HERE, "SCAN3_1645.md")
A = ["JPNIDXJPY", "AUSIDXAUD", "GBRIDXGBP", "CHIIDXUSD", "SGDIDXSGD"]
COST = 0.0002
ts, sh = SC.ts, SC.sh


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    cand, ncell = [], 0
    for sym in A:
        s, _ = FX.load(sym); df = pd.DataFrame({"r": s.values, "h": s.index.hour, "d": s.index.normalize().tz_localize(None)}); df = df[(df.d.dt.dayofweek < 5) & (df.d <= "2026-10-31") & (df.d >= "2016-01-01") & (df.r.abs() < 0.05)]
        piv = df.pivot_table(index="d", columns="h", values="r", aggfunc="sum"); best = []
        for h in range(23):
            if h not in piv or h + 1 not in piv:
                continue
            w = (piv[h] + piv[h + 1]).dropna(); ncell += 1; t = ts(w[w.index <= "2021-12-31"])
            if abs(t) >= 3.5:
                best.append((abs(t), h, w))
        best.sort(key=lambda z: -z[0]); kept = []
        for at, h, w in best:
            if all(abs(h - k) > 1 for k in kept):
                kept.append(h); cand.append((sym, h, w))
    out = ["# #1645：假設 H58 亞洲／英國股指 CFD 全日時段規律——2016–2021 搵、2022–2026 驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；UTC 兩個鐘視窗；共 {ncell} 格；發現期 |t| ≥ 3.5；單位：點子", "",
           "| 資產 | UTC 視窗 | 方向 | 發現期（t，日數） | 驗證期（t） | 驗證÷發現 | 驗證期扣成本 Sharpe | 通過 | 賺錢 | 備註 |", "|---|---|---|---|---|---|---|---|---|---|"]
    npass = nmoney = 0
    for sym, h, w in cand:
        d, v = w[w.index <= "2021-12-31"], w[w.index >= "2022-01-01"]; sg = np.sign(d.mean()); d, v = sg * d, sg * v; n = v - COST; ps = v.mean() > 0 and ts(v) >= 2.5 and v.mean() >= 0.75 * d.mean(); mn = ps and sh(n) > 0.5; roll = h in (20, 21, 22); npass += ps; nmoney += mn
        out.append(f"| {sym} | {h}–{h + 2} 點 | {'做多' if sg > 0 else '做空'} | {bp(d.mean())}（{ts(d):+.1f}，{len(d)}） | {bp(v.mean())}（{ts(v):+.1f}） | {v.mean() / d.mean():.2f} | {sh(n):.2f} | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} | {'換日時段，疑似買入價假象' if roll else ''} |")
    out += ["", f"- 入選 {len(cand)} 格；通過 {npass} 格；賺錢 {nmoney} 格（落喺換日時段嘅要另外核對）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
