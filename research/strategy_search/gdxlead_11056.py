"""[IDEAS #11056] 假設 R57：金礦股跑贏金價 → 之後一週金價偏強。規格同門檻以 IDEAS 預先登記為準（11-17 12:40 UTC），只測一次。
用法：python3 research/strategy_search/gdxlead_11056.py → GDXLEAD_11056.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd_1558 as CW   # noqa: E402  price()
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "GDXLEAD_11056.md")
START, END, TC, SPLIT = "2006-07-01", "2026-10-31", 0.0005, "2016-01-01"


def weekly(px, look):
    gdx, gld = PM.series("GDX"), PM.series("GLD"); d = pd.concat([gdx.rename("x"), gld.rename("g")], axis=1).dropna(); d = d[d.index <= END]
    S = np.log(d.x / d.x.shift(look)) - np.log(d.g / d.g.shift(look)); px = px[px.index <= END].dropna(); rows = []
    for f in d.index[d.index.dayofweek == 4]:
        if f < pd.Timestamp(START) or not np.isfinite(S.loc[f]):
            continue
        p0, p1 = px.asof(f), px.asof(f + pd.Timedelta(days=7))
        if f + pd.Timedelta(days=7) > pd.Timestamp(END) or not (np.isfinite(p0) and np.isfinite(p1)):
            continue
        rows.append((f, float(S.loc[f]), p1 / p0 - 1))
    W = pd.DataFrame(rows, columns=["d", "S", "r"]).set_index("d"); pos = (W.S > 0).astype(float)
    W["x"] = pos * W.r - TC * pos.diff().abs().fillna(pos.iloc[0]); W["pos"] = pos; return W


def alpha(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.r.values]), W.x.values, lag=4); return float(b[0]), float(t[0])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    G = weekly(CW.price("stooq:xauusd"), 20); a, t = alpha(G); A, B = G[G.index < SPLIT], G[G.index >= SPLIT]; aA, tA = alpha(A); aB, tB = alpha(B)
    z = (G.S - G.S.mean()) / G.S.std(); bs, tsl = HC.nw(np.column_stack([np.ones(len(G)), z.values]), G.r.values, lag=4)
    l3, l12 = G[G.index >= "2023-11-01"], G[G.index >= "2025-11-01"]; a3, t3 = alpha(l3)
    Sv = weekly(CW.price("stooq:xagusd"), 20); su, sd = Sv.r[Sv.pos == 1].mean(), Sv.r[Sv.pos == 0].mean(); G60 = weekly(CW.price("stooq:xauusd"), 60); a60, t60 = alpha(G60)
    c1 = a > 0 and t >= 2.5; c2 = bs[1] > 0; c3 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c4 = l3.x.sum() >= l3.r.sum() - 0.03 and l12.x.sum() >= l12.r.sum() - 0.03 and a3 > 0; c5 = su > sd; c6 = a60 > 0
    ok = c1 and c2 and c3 and c4 and c5 and c6
    out = ["# #11056：假設 R57 金礦股跑贏金價 → 之後一週金價", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；S＝GDX 20 日對數回報 − GLD；S > 0 → 下一週持有黃金；扣 0.05%；{len(G)} 週（{G.index[0]:%Y-%m}–{G.index[-1]:%Y-%m}）；持倉週佔 {100 * G.pos.mean():.0f}%；只讀研究，只測一次", "",
           f"- 金價下一週：S > 0 之後 {pc(G.r[G.pos == 1].mean())}、S ≤ 0 之後 {pc(G.r[G.pos == 0].mean())}；斜率每 1 個標準差 {pc(bs[1])}（t {tsl[1]:+.2f}）", "",
           "| 檢驗 | alpha 每週 | t |", "|---|---|---|",
           f"| **全期** | {pc(a)} | {t:+.2f} |", f"| 前半（–2015） | {pc(aA)} | {tA:+.2f} |", f"| 後半（2016 起） | {pc(aB)} | {tB:+.2f} |", f"| 最近 3 年 | {pc(a3)} | {t3:+.2f} |", f"| 回望 60 日 | {pc(a60)} | {t60:+.2f} |", "",
           f"- 白銀下一週：S > 0 之後 {pc(su)}、S ≤ 0 之後 {pc(sd)}",
           f"- 最近 3 年：策略 {pc(l3.x.sum())}、持有 {pc(l3.r.sum())}；最近 12 個月：策略 {pc(l12.x.sum())}、持有 {pc(l12.r.sum())}",
           f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 斜率 > 0：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) 白銀：{'✓' if c5 else '✗'}；(6) 60 日：{'✓' if c6 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
