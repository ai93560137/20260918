"""[IDEAS #1626] 假設 H41：全日時段規律——2016–2021 搵、2022–2026 驗，驗證期唔可以弱過發現期。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/scan2_1626.py → SCAN2_1626.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "SCAN2_1626.md")
D0, D1, V0 = "2016-01-01", "2021-12-31", "2022-01-01"
ts, sh = SC.ts, SC.sh


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    cand, ncell = [], 0
    for sym, (cost, _) in SC.A.items():
        s = SC.load(sym); loc = s.index.tz_convert("Europe/London"); df = pd.DataFrame({"r": s.values, "h": loc.hour, "d": loc.normalize().tz_localize(None)}); df = df[(df.d.dt.dayofweek < 5) & (df.d <= "2026-10-31") & (df.d >= D0)]
        piv = df.pivot_table(index="d", columns="h", values="r", aggfunc="sum"); best = []
        for h in range(19):
            if h not in piv or h + 1 not in piv:
                continue
            w = (piv[h] + piv[h + 1]).dropna(); ncell += 1; t = ts(w[w.index <= D1])
            if abs(t) >= 3.5:
                best.append((abs(t), h, w))
        best.sort(key=lambda z: -z[0]); kept = []
        for at, h, w in best:
            if all(abs(h - k) > 1 for k in kept):
                kept.append(h); cand.append((sym, h, w, cost))
    out = ["# #1626：假設 H41 全日時段規律——2016–2021 搵、2022–2026 驗（唔可以減弱）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；倫敦時間兩個鐘視窗，避開 20–24 點；共 {ncell} 格；入選門檻 發現期 |t| ≥ 3.5；單位：點子（0.01%）", "",
           "| 資產 | 倫敦視窗 | 方向 | 發現期（t） | 驗證期（t） | 驗證÷發現 | 驗證期扣成本 Sharpe | 通過 | 賺錢 | 備註 |", "|---|---|---|---|---|---|---|---|---|---|"]
    npass = nmoney = 0
    for sym, h, w, cost in cand:
        d, v = w[w.index <= D1], w[w.index >= V0]; sg = np.sign(d.mean()); d, v = sg * d, sg * v; n = v - cost; ps = v.mean() > 0 and ts(v) >= 2.5 and v.mean() >= 0.75 * d.mean(); mn = ps and sh(n) > 0.5; seen = (sym, h) in SC.SEEN; npass += ps and not seen; nmoney += mn and not seen
        out.append(f"| {sym} | {h}–{h + 2} 點 | {'做多' if sg > 0 else '做空'} | {bp(d.mean())}（{ts(d):+.1f}） | {bp(v.mean())}（{ts(v):+.1f}） | {v.mean() / d.mean():.2f} | {sh(n):.2f} | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} | {'已睇過（對照）' if seen else ''} |")
    out += ["", f"- 入選 {len(cand)} 格；未睇過而通過 {npass} 格；未睇過而賺錢 {nmoney} 格", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
