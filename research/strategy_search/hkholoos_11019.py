"""[IDEAS #11019] 假設 R20：#11018 樣本外——內地休市日恒指日內 10:00→16:00，Dukascopy 恒指 CFD 每小時 2015-01–2018-11-09。
規格同門檻以 IDEAS 預先登記為準（11-17 00:20 UTC），只測一次。
用法：python3 research/strategy_search/hkholoos_11019.py → HKHOLOOS_11019.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX     # noqa: E402
import hkreopen_1658 as HR   # noqa: E402

OUT = os.path.join(HERE, "HKHOLOOS_11019.md")
COST = 0.0003
HOURS = [10, 11, 13, 14, 15]


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def welch(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    s, _ = FX.load("HKGIDXHKD"); hk = s.index.tz_convert("Asia/Hong_Kong")
    df = pd.DataFrame({"r": s.values, "h": hk.hour, "d": hk.normalize().tz_localize(None)})
    df = df[(df.d >= "2015-01-01") & (df.d <= "2026-10-26") & (df.r.abs() < 0.08) & (df.d.dt.dayofweek < 5)]
    m = df[df.h.isin(HOURS)]; cnt = m.groupby("d").r.count(); R = m.groupby("d").r.sum()[cnt == len(HOURS)]
    sh = HR.yahoo_ohlcv("000001.SS"); R = R[R.index <= sh.index.max()]
    hol = ~R.index.isin(sh.index)
    oos = R.index <= pd.Timestamp("2018-11-09"); later = R.index >= pd.Timestamp("2018-11-12")
    H, N = R[oos & hol], R[oos & ~hol]; net = H - COST; tw = welch(H, N)
    c1 = H.mean() > 0 and ts(H) >= 2.0; c2 = tw >= 1.5; c3 = net.mean() > 0
    ok = c1 and c2 and c3
    H2, N2 = R[later & hol], R[later & ~hol]
    out = ["# #11019：假設 R20 #11018 樣本外——內地休市日恒指日內 10:00→16:00（Dukascopy CFD 每小時）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy HKGIDXHKD 每小時買入價；每日＝香港 10、11、13、14、15 點棒回報合計（要 5 根齊）；休市日＝上證冇開市；只讀研究，只測一次", "",
           "| 段 | 休市日（t） | 日數 | 普通日 | Welch | 扣 0.03% |", "|---|---|---|---|---|---|",
           f"| **樣本外 2015-01–2018-11-09** | {pc(H.mean())}（{ts(H):+.2f}） | {len(H)} | {pc(N.mean())}（{len(N)}） | {tw:+.2f} | {pc(net.mean())} |",
           f"| 只報：2018-11–2026-10（同期貨 #11018 對照） | {pc(H2.mean())}（{ts(H2):+.2f}） | {len(H2)} | {pc(N2.mean())}（{len(N2)}） | {welch(H2, N2):+.2f} | {pc((H2 - COST).mean())} |", "",
           f"- (1) 樣本外平均 > 0、t ≥ 2.0：{'✓' if c1 else '✗'}；(2) Welch ≥ 1.5：{'✓' if c2 else '✗'}；(3) 扣成本 > 0：{'✓' if c3 else '✗'}",
           "- 樣本外按年：" + "、".join(f"{y} {pc(g.mean())}（{len(g)}）" for y, g in H.groupby(H.index.year)),
           "- 樣本外逐日：" + "、".join(f"{d:%y%m%d} {pc(v)}" for d, v in H.items()), "",
           f"## 判決：**{'✅ 樣本外通過' if ok else '❌ 樣本外唔通過'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
