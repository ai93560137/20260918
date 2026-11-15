"""[IDEAS #1642] 假設 H55：亞洲股指「每月第幾個交易日／星期幾」——2005–2015 搵、2016–2026 驗。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/asiacal_1642.py → ASIACAL_1642.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import domscan_1616 as DS  # noqa: E402
import premia_1453 as PM   # noqa: E402

OUT = os.path.join(HERE, "ASIACAL_1642.md")
IDX = ["^HSI", "^HSCE", "000001.SS", "399001.SZ", "^N225", "^KS11", "^TWII", "^STI", "^AXJO", "^NSEI"]
COST = 0.0006


def main():
    out = ["# #1642：假設 H55 亞洲股指「每月第幾個交易日／星期幾」——2005–2015 搵、2016–2026 驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 指數日線；發現期 |t| ≥ 3.5 入選；單位 %", "",
           "| 指數 | 位置 | 方向 | 發現期每次（t，次數） | 驗證期每次（t） | 驗證÷發現 | 驗證期扣成本（t） | 通過 | 賺錢 |", "|---|---|---|---|---|---|---|---|---|"]
    ncell = nsel = npass = nmoney = 0; top = []
    for tk in IDX:
        r = PM.series(tk).pct_change().dropna(); r = r[(r.index >= "2005-01-01") & (r.index <= "2026-10-31") & (r.abs() < 0.2)]; m = pd.Series(r.index.to_period("M"), index=r.index); fwd = m.groupby(m).cumcount(); back = m.groupby(m).cumcount(ascending=False)
        pos = [(f"月頭第 {k + 1} 日", fwd == k) for k in range(10)] + [(f"倒數第 {k + 1} 日", back == k) for k in range(10)] + [(f"星期{'一二三四五'[d]}", pd.Series(r.index.dayofweek == d, index=r.index)) for d in range(5)]
        for lab, sel in pos:
            x = r[sel]; d, v = x[x.index < "2016-01-01"], x[x.index >= "2016-01-01"]; ncell += 1; t = DS.ts(d); top.append((abs(t), tk, lab, t))
            if abs(t) < 3.5:
                continue
            sg = np.sign(d.mean()); d, v = sg * d, sg * v; n = v - COST; ps = v.mean() > 0 and DS.ts(v) >= 2.5 and v.mean() >= 0.75 * d.mean(); mn = ps and n.mean() > 0 and DS.ts(n) >= 2; nsel += 1; npass += ps; nmoney += mn
            out.append(f"| {tk} | {lab} | {'做多' if sg > 0 else '做空'} | {100 * d.mean():+.3f}（{DS.ts(d):+.1f}，{len(d)}） | {100 * v.mean():+.3f}（{DS.ts(v):+.1f}） | {v.mean() / d.mean():.2f} | {100 * n.mean():+.3f}（{DS.ts(n):+.1f}） | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} |")
    top.sort(reverse=True)
    out += ["", f"- 共 {ncell} 格；入選 {nsel} 格；通過 {npass} 格；賺錢 {nmoney} 格", "- 發現期 |t| 最大五格（未入選都列出）：" + "、".join(f"{tk} {lab}（t {t:+.2f}）" for _, tk, lab, t in top[:5]), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
