"""[IDEAS #1617] 假設 H33：「星期幾」規律，機械式前半搵（–2012）、後半驗（2013–2026）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/dowscan_1617.py → DOWSCAN_1617.md"""
import datetime as dt
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import domscan_1616 as DS  # noqa: E402

OUT = os.path.join(HERE, "DOWSCAN_1617.md")


def main():
    out = ["# #1617：假設 H33「星期幾」規律——機械式前半搵、後半驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；日線；發現期 –2012-12（|t| ≥ 3.5 入選），驗證期 2013-01–2026-10；回報單位 %（美債行係價格換算 −8.5×孳息變動）；方向＝發現期方向", "",
           "| 資產 | 星期 | 方向 | 發現期每次（t，次數） | 驗證期每次（t，次數） | 驗證期扣成本（t） | 最近 5 年扣成本 | 通過 | 賺錢 |", "|---|---|---|---|---|---|---|---|---|"]
    ncell = nsel = npass = nmoney = 0
    for nm, (kind, tk, cost) in DS.A.items():
        r = DS.rets(kind, tk)
        if kind == "d":
            r = -8.5 * r; cost = 0.0002; nm = "美債 10 年（價格換算）"
        for d in range(5):
            x = r[r.index.dayofweek == d]; a, v = x[x.index < "2013-01-01"], x[x.index >= "2013-01-01"]; ncell += 1; t = DS.ts(a)
            if abs(t) < 3.5:
                continue
            sg = np.sign(a.mean()); a, v = sg * a, sg * v; n = v - cost; n5 = n[n.index >= "2021-11-01"]; ps = v.mean() > 0 and DS.ts(v) >= 2.5 and v.mean() >= a.mean() / 2; mn = ps and n.mean() > 0 and DS.ts(n) >= 2 and n5.mean() > 0
            nsel += 1; npass += ps; nmoney += mn
            out.append(f"| {nm} | 星期{'一二三四五'[d]} | {'做多' if sg > 0 else '做空'} | {100 * a.mean():+.3f}（{DS.ts(a):+.1f}，{len(a)}） | {100 * v.mean():+.3f}（{DS.ts(v):+.1f}，{len(v)}） | {100 * n.mean():+.3f}（{DS.ts(n):+.1f}） | {100 * n5.mean():+.3f} | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} |")
    out += ["", f"- 共 {ncell} 格；入選 {nsel} 格；通過驗證 {npass} 格；賺錢 {nmoney} 格", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
