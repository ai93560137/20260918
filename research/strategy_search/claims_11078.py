"""[IDEAS #11078] 假設 R79：首次申領失業救濟 4 週急升 → 之後一週美股偏弱。規格同門檻以 IDEAS 預先登記為準（11-17 13:16 UTC），只測一次。
用法：python3 research/strategy_search/claims_11078.py → CLAIMS_11078.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "CLAIMS_11078.md")
START, END, TC, SPLIT = "1990-01-01", "2026-10-31", 0.0002, "2008-01-01"


def zser():
    c = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_ICSA.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); c.index = pd.to_datetime(c.index)
    m4 = c.rolling(4).mean(); C = np.log(m4) - np.log(m4.shift(13)); z = (C - C.rolling(156).mean().shift(1)) / C.rolling(156).std().shift(1)
    z.index = z.index + pd.Timedelta(days=5)   # 截至星期六嘅一週，下個星期四公佈
    return z.dropna()


def weekly(px, z):
    px = px[px.index <= END].dropna(); rows = []
    for f in pd.date_range(START, END, freq="W-FRI"):
        zz = z[z.index <= f]
        if not len(zz) or (f - zz.index[-1]).days > 8:
            continue
        p0, p1 = px.asof(f), px.asof(f + pd.Timedelta(days=7))
        if f + pd.Timedelta(days=7) <= pd.Timestamp(END) and np.isfinite(p0) and np.isfinite(p1):
            rows.append((f, float(zz.iloc[-1]), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d")


def slope(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    z = zser(); W = weekly(PM.series("^SP500TR"), z); b, t = slope(W); ba, ta = slope(W[W.index < SPLIT]); bb, tb = slope(W[W.index >= SPLIT]); br, tr = slope(weekly(PM.series("^RUT"), z))
    pos = (W.z < 1).astype(float); X = pos * W.r - TC * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), W.r.values]), X.values, lag=4)
    l3 = X.index >= "2023-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), W.r[l3].values]), X[l3].values, lag=4)
    c1 = b < 0 and t <= -2.5; c2 = al[0] > 0; c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = a3[0] > 0; c5 = br < 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11078：假設 R79 首次申領失業救濟急升 → 之後一週美股", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED ICSA；C＝4 週平均對 13 週前；z 對之前 156 週；{len(W)} 週（{W.index[0]:%Y-%m}–{W.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **標普全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2007） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2008 起） | {pc(bb)} | {tb:+.2f} |", f"| 羅素 2000 | {pc(br)} | {tr:+.2f} |", "",
           f"- 交易關（z ≥ 1 空倉）：空倉週佔 {100 * (1 - pos.mean()):.0f}%；alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0])}（t {t3[0]:+.2f}）",
           f"- (1) 斜率 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) 羅素：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
