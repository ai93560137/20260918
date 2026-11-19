"""[IDEAS #1627] 假設 H42：「每月第幾個交易日／星期幾」——2010–2018 搵、2019–2026 驗（唔可以減弱），加入富途買到嘅 ETF。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/calscan2_1627.py → CALSCAN2_1627.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import domscan_1616 as DS  # noqa: E402

OUT = os.path.join(HERE, "CALSCAN2_1627.md")
ETF = ["SPY", "QQQ", "IWM", "EFA", "EEM", "GLD", "SLV", "USO", "TLT", "IEF", "LQD", "HYG", "EMB", "XLF", "XLE", "XLK", "XLU", "VNQ"]
KNOWN = {("TLT", "倒數第 1 日"), ("IEF", "倒數第 1 日"), ("TLT", "倒數第 2 日"), ("IEF", "倒數第 2 日"), ("LQD", "倒數第 1 日"), ("HYG", "倒數第 1 日"), ("EMB", "倒數第 1 日")}
COST = 0.0005


def main():
    A = {k: v for k, v in DS.A.items() if v[0] != "d"}; A.update({e: ("y", e, COST) for e in ETF})
    out = ["# #1627：假設 H42「每月第幾個交易日／星期幾」——2010–2018 搵、2019–2026 驗（唔可以減弱）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；日線收市對收市；發現期 2010-01–2018-12（|t| ≥ 3.8 入選）；驗證期 2019-01–2026-10；成本一律 0.05%／次；單位 %", "",
           "| 資產 | 位置 | 方向 | 發現期每次（t，次數） | 驗證期每次（t） | 驗證÷發現 | 最近 4 年 | 驗證期扣成本（t） | 通過 | 賺錢 | 備註 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    ncell = nsel = npass = nmoney = 0
    for nm, (kind, tk, _) in A.items():
        try:
            r = DS.rets(kind, tk)
        except Exception as exc:  # noqa: BLE001
            print("冇數據", nm, str(exc)[:60]); continue
        r = r[r.index >= "2010-01-01"]; m = pd.Series(r.index.to_period("M"), index=r.index); fwd = m.groupby(m).cumcount(); back = m.groupby(m).cumcount(ascending=False)
        pos = [(f"月頭第 {k + 1} 日", fwd == k) for k in range(10)] + [(f"倒數第 {k + 1} 日", back == k) for k in range(10)] + [(f"星期{'一二三四五'[d]}", pd.Series(r.index.dayofweek == d, index=r.index)) for d in range(5)]
        for lab, sel in pos:
            x = r[sel]; d, v = x[x.index < "2019-01-01"], x[x.index >= "2019-01-01"]; ncell += 1; t = DS.ts(d)
            if abs(t) < 3.8:
                continue
            sg = np.sign(d.mean()); d, v = sg * d, sg * v; v4 = v[v.index >= "2022-11-01"]; n = v - COST; ps = v.mean() > 0 and DS.ts(v) >= 2.5 and v.mean() >= 0.75 * d.mean() and v4.mean() >= 0.5 * d.mean(); mn = ps and n.mean() > 0 and DS.ts(n) >= 2
            kn = (nm, lab) in KNOWN; nsel += 1; npass += ps and not kn; nmoney += mn and not kn
            out.append(f"| {nm} | {lab} | {'做多' if sg > 0 else '做空'} | {100 * d.mean():+.3f}（{DS.ts(d):+.1f}，{len(d)}） | {100 * v.mean():+.3f}（{DS.ts(v):+.1f}） | {v.mean() / d.mean():.2f} | {100 * v4.mean():+.3f} | {100 * n.mean():+.3f}（{DS.ts(n):+.1f}） | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} | {'已知（月尾債券）' if kn else ''} |")
    out += ["", f"- 共 {ncell} 格；入選 {nsel} 格；未知而通過 {npass} 格；未知而賺錢 {nmoney} 格", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
