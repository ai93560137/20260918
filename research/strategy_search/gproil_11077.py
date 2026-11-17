"""[IDEAS #11077] 假設 R78：地緣政治風險急升 → 之後一週油價偏強。規格同門檻以 IDEAS 預先登記為準（11-17 13:15 UTC），只測一次。
數據：GPR（本機 GPR_CSV，唔入 repo）；FRED DCOILWTICO；Yahoo BZ=F。
用法：GPR_CSV=<本機 daily.csv> python3 research/strategy_search/gproil_11077.py → GPROIL_11077.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gpr_11059 as GP    # noqa: E402  zser()、weekly()、slope()
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "GPROIL_11077.md")
TC, SPLIT = 0.0008, "2006-01-01"


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    GP.START = "1987-01-01"
    w = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_DCOILWTICO.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); w.index = pd.to_datetime(w.index); w = w[w > 0]
    z = GP.zser(); W = GP.weekly(w, z); W = W[W.r.abs() < 0.5]
    b, t = GP.slope(W); A, B = W[W.index < SPLIT], W[W.index >= SPLIT]; ba, ta = GP.slope(A); bb, tb = GP.slope(B)
    Bz = GP.weekly(PM.series("BZ=F"), z); Bz = Bz[Bz.r.abs() < 0.5]; bz, tz = GP.slope(Bz)
    pos = (W.z >= 1).astype(float); X = pos * W.r - TC * pos.diff().abs().fillna(pos.iloc[0]); al, tal = HC.nw(np.column_stack([np.ones(len(X)), W.r.values]), X.values, lag=4)
    l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = l3.sum() > 0 and l12.sum() > 0; c5 = bz > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11077：假設 R78 地緣政治風險急升 → 之後一週油價", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；GPR z 同 #11059；WTI 現貨（FRED）；{len(W)} 週（{W.index[0]:%Y-%m}–{W.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **WTI 全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2005） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2006 起） | {pc(bb)} | {tb:+.2f} |", f"| 布蘭特（2007 起） | {pc(bz)} | {tz:+.2f} |", "",
           f"- WTI 下一週：z ≥ 1 之後 {pc(W.r[pos == 1].mean())}（{int(pos.sum())} 週）、其餘 {pc(W.r[pos == 0].mean())}",
           f"- 交易關（z ≥ 1 持有一週）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 {pc(l3.sum())}；最近 12 個月 {pc(l12.sum())}",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) 布蘭特：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
