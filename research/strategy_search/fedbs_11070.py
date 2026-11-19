"""[IDEAS #11070] 假設 R71：聯儲局資產負債表擴張 → 之後金價偏強。規格同門檻以 IDEAS 預先登記為準（11-17 13:05 UTC），只測一次。
用法：python3 research/strategy_search/fedbs_11070.py → FEDBS_11070.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd_1558 as CW   # noqa: E402
import hkctrl_1661 as HC  # noqa: E402

OUT = os.path.join(HERE, "FEDBS_11070.md")
START, END, TC, SPLIT = "2003-06-01", "2026-10-31", 0.0005, "2015-01-01"


def weekly(px):
    w = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_WALCL.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); w.index = pd.to_datetime(w.index)
    S = np.log(w / w.shift(13)); px = px[px.index <= END].dropna(); rows = []
    for f in pd.date_range(START, END, freq="W-FRI"):
        s = S[S.index <= f - pd.Timedelta(days=2)]   # 週三數據、週四公佈 → 星期五用
        if not len(s) or not np.isfinite(s.iloc[-1]) or (f - s.index[-1]).days > 9:
            continue
        p0, p1 = px.asof(f), px.asof(f + pd.Timedelta(days=7))
        if f + pd.Timedelta(days=7) <= pd.Timestamp(END) and np.isfinite(p0) and np.isfinite(p1):
            rows.append((f, float(s.iloc[-1]), p1 / p0 - 1))
    W = pd.DataFrame(rows, columns=["d", "S", "r"]).set_index("d"); W["z"] = (W.S - W.S.mean()) / W.S.std(); return W


def slope(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    G = weekly(CW.price("stooq:xauusd")); b, t = slope(G); A, B = G[G.index < SPLIT], G[G.index >= SPLIT]; ba, ta = slope(A); bb, tb = slope(B); bs, tS = slope(weekly(CW.price("stooq:xagusd")))
    pos = (G.S > 0).astype(float); X = pos * G.r - TC * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), G.r.values]), X.values, lag=4)
    l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = X[l3].sum() >= G.r[l3].sum() - 0.03 and X[l12].sum() >= G.r[l12].sum() - 0.03; c5 = bs > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11070：假設 R71 聯儲局資產負債表擴張 → 之後金價", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；S＝WALCL 13 週對數變動；{len(G)} 週（{G.index[0]:%Y-%m}–{G.index[-1]:%Y-%m}）；擴張週佔 {100 * pos.mean():.0f}%；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **黃金全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2014） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2015 起） | {pc(bb)} | {tb:+.2f} |", f"| 白銀 | {pc(bs)} | {tS:+.2f} |", "",
           f"- 交易關（擴張先持有）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 策略 {pc(X[l3].sum())}、持有 {pc(G.r[l3].sum())}；最近 12 個月 策略 {pc(X[l12].sum())}、持有 {pc(G.r[l12].sum())}",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) 白銀：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
