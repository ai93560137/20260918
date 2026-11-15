"""[IDEAS #1646] 假設 H59：比特幣 UTC 每個鐘規律——2019–2022 搵、2023–2026 驗。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/btchour_1646.py → BTCHOUR_1646.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402
import scan_1597 as SC    # noqa: E402

OUT = os.path.join(HERE, "BTCHOUR_1646.md")


def main():
    s, _ = FX.load("BTCUSD"); df = pd.DataFrame({"r": s.values, "h": s.index.hour, "d": s.index.normalize().tz_localize(None)}); df = df[(df.d.dt.dayofweek < 5) & (df.d <= "2026-10-31") & (df.d >= "2019-01-01") & (df.r.abs() < 0.2)]
    piv = df.pivot_table(index="d", columns="h", values="r", aggfunc="sum"); ts = SC.ts
    out = ["# #1646：假設 H59 比特幣全日時段規律——2019–2022 搵、2023–2026 驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy BTCUSD 每小時買入價，平日；UTC 每個鐘 24 格；發現期 |t| ≥ 3.5；單位：點子", "",
           "| UTC 鐘 | 方向 | 發現期（t，日數） | 驗證期（t） | 驗證÷發現 | 驗證期扣 0.10%（t） | 通過 | 賺錢 | 備註 |", "|---|---|---|---|---|---|---|---|---|"]
    nsel = npass = 0; top = []
    for h in range(24):
        w = piv[h].dropna(); d, v = w[w.index <= "2022-12-31"], w[w.index >= "2023-01-01"]; t = ts(d); top.append((abs(t), h, t))
        if abs(t) < 3.5:
            continue
        sg = np.sign(d.mean()); d, v = sg * d, sg * v; n = v - 0.0010; ps = v.mean() > 0 and ts(v) >= 2.5 and v.mean() >= 0.75 * d.mean(); mn = ps and n.mean() > 0 and ts(n) >= 2; roll = h in (21, 22); nsel += 1; npass += ps and not roll
        out.append(f"| {h}–{h + 1} | {'做多' if sg > 0 else '做空'} | {1e4 * d.mean():+.1f}（{ts(d):+.1f}，{len(d)}） | {1e4 * v.mean():+.1f}（{ts(v):+.1f}） | {v.mean() / d.mean():.2f} | {1e4 * n.mean():+.1f}（{ts(n):+.1f}） | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} | {'換日時段假象' if roll else ''} |")
    top.sort(reverse=True)
    out += ["", f"- 入選 {nsel} 格；通過（唔計換日時段）{npass} 格；發現期 |t| 最大三格：" + "、".join(f"UTC {h} 點（t {t:+.2f}）" for _, h, t in top[:3]), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
