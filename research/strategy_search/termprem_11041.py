"""[IDEAS #11041] 假設 R42：孳息曲線斜率擇時長債（期限溢價）。規格同門檻以 IDEAS 預先登記為準（11-17 12:13 UTC），只測一次。
用法：python3 research/strategy_search/termprem_11041.py → TERMPREM_11041.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "TERMPREM_11041.md")
MD = os.path.join(HERE, "..", "macro_data")
START, END, TC, SPLIT = "2001-01-01", "2026-10-31", 0.0002, "2014-01-01"


def fred(s):
    y = pd.read_csv(os.path.join(MD, f"fred_{s}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); y.index = pd.to_datetime(y.index); return y


def monthly():
    y10 = fred("DGS10"); y10 = y10[y10.index <= END].resample("ME").last(); tb = fred("TB3MS"); tb.index = tb.index + pd.offsets.MonthEnd(0); tb = tb.shift(1)   # 上一個月值
    zn = PM.series("ZN=F"); zn = zn[zn.index <= END].resample("ME").last()
    m = pd.concat([y10.rename("y"), tb.rename("tb"), zn.rename("zn")], axis=1); m["S"] = m.y - m.tb
    m["rz"] = m.zn.pct_change(fill_method=None); m["xr"] = -8 * m.y.diff() / 100 + m.y.shift(1) / 1200 - m.tb / 1200
    m["med"] = m.S.rolling(60, min_periods=60).median(); return m


def nwreg(y, x):
    ok = y.notna() & x.notna(); b, t = HC.nw(np.column_stack([np.ones(int(ok.sum())), x[ok].values]), y[ok].values, lag=3); return float(b[0]), float(t[0]), float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    m = monthly(); pos = (m.S > m.med).astype(float).where(m.med.notna()).shift(1)
    x = pos * m.rz - TC * pos.diff().abs().fillna(0); ok = (x.index >= START) & pos.notna() & m.rz.notna(); X, R = x[ok], m.rz[ok]
    a, ta, _, _ = nwreg(X, R); _, _, bS, tS = nwreg(m.rz.shift(-1)[(m.index >= START)], m.S[(m.index >= START)])
    A, B = X.index < SPLIT, X.index >= SPLIT; aA, tA, _, _ = nwreg(X[A], R[A]); aB, tB, _, _ = nwreg(X[B], R[B])
    l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"
    _, _, bX, tX = nwreg(m.xr.shift(-1)[(m.index >= START)], m.S[(m.index >= START)])
    c1 = a > 0 and ta >= 2.5; c2 = bS > 0 and tS >= 2.5; c3 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c4 = X[l3].sum() >= 0 and X[l12].sum() >= 0; c5 = bX > 0
    ok_ = c1 and c2 and c3 and c4 and c5
    out = ["# #11041：假設 R42 孳息曲線斜率擇時長債（期限溢價）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；S＝10 年孳息月尾 − 3 個月國庫券（上月值）；S 高過 60 個月中位數 → 下個月持有 ZN；扣 0.02%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；持倉月佔 {100 * pos[ok].mean():.0f}%；只讀研究，只測一次", "",
           "| 檢驗 | 數值 | t |", "|---|---|---|",
           f"| 策略 alpha（年化，對持有 ZN） | {pc(a * 12)} | {ta:+.2f} |", f"| 前半 alpha | {pc(aA * 12)} | {tA:+.2f} |", f"| 後半 alpha | {pc(aB * 12)} | {tB:+.2f} |",
           f"| 下個月 ZN 回報對 S 斜率（每 1 個百分點） | {pc(bS)} | {tS:+.2f} |", f"| 孳息計 10 年債超額回報對 S 斜率 | {pc(bX)} | {tX:+.2f} |", "",
           f"- 最近 3 年：策略 {pc(X[l3].sum())}、持有 {pc(R[l3].sum())}；最近 12 個月：策略 {pc(X[l12].sum())}、持有 {pc(R[l12].sum())}",
           f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 斜率 t ≥ 2.5：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 近年 ≥ 0：{'✓' if c4 else '✗'}；(5) 孳息版斜率 > 0：{'✓' if c5 else '✗'}",
           "- 按年策略：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
           f"## 判決：**{'✅ 合格' if ok_ else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
