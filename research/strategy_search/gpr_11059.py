"""[IDEAS #11059] 假設 R60：地緣政治風險急升 → 之後一週金價偏強。規格同門檻以 IDEAS 預先登記為準（11-17 12:44 UTC），只測一次。
數據：Caldara–Iacoviello 每日 GPR（www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls → LibreOffice 轉 CSV；條款未明，只放本機 GPR_CSV，唔入 repo）；Stooq 金價；FRED DEXSZUS。
用法：GPR_CSV=<本機 daily.csv> python3 research/strategy_search/gpr_11059.py → GPR_11059.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd_1558 as CW   # noqa: E402
import hkctrl_1661 as HC  # noqa: E402

OUT = os.path.join(HERE, "GPR_11059.md")
GPR = os.environ.get("GPR_CSV", "/tmp/gpr_daily.csv")
START, END, TC, SPLIT = "1986-01-01", "2026-10-31", 0.0005, "2006-01-01"


def zser():
    g = pd.read_csv(GPR, usecols=["DAY", "GPRD"]).dropna(); g.index = pd.to_datetime(g.DAY.astype(int).astype(str)); g = g.GPRD.astype(float); g = g[g > 0]
    lg = np.log(g); ma7 = np.log(g.rolling(7).mean()); mu = lg.rolling(365).mean().shift(7); sd = lg.rolling(365).std().shift(7)
    return (ma7 - mu) / sd


def weekly(px, z):
    px = px[px.index <= END].dropna(); rows = []
    for f in pd.date_range(START, END, freq="W-FRI"):
        zz = z[z.index <= f - pd.Timedelta(days=1)]
        if not len(zz) or not np.isfinite(zz.iloc[-1]):
            continue
        p0, p1 = px.asof(f), px.asof(f + pd.Timedelta(days=7))
        if f + pd.Timedelta(days=7) > pd.Timestamp(END) or not (np.isfinite(p0) and np.isfinite(p1)):
            continue
        rows.append((f, float(zz.iloc[-1]), p1 / p0 - 1))
    W = pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d"); return W


def slope(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    z = zser(); G = weekly(CW.price("stooq:xauusd"), z)
    b, t = slope(G); A, B = G[G.index < SPLIT], G[G.index >= SPLIT]; ba, ta = slope(A); bb, tb = slope(B)
    pos = (G.z >= 1).astype(float); X = pos * G.r - TC * pos.diff().abs().fillna(pos.iloc[0]); al, tal = HC.nw(np.column_stack([np.ones(len(X)), G.r.values]), X.values, lag=4)
    l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    chf = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_DEXSZUS.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); chf.index = pd.to_datetime(chf.index)
    C = weekly(1 / chf, z); bc, tc = slope(C)
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = l3.sum() > 0 and l12.sum() > 0; c5 = bc > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11059：假設 R60 地緣政治風險急升 → 之後一週金價", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；GPR 每日指數（本機，唔入 repo）；z＝ln(7 日平均) 對之前 365 日；{len(G)} 週（{G.index[0]:%Y-%m}–{G.index[-1]:%Y-%m}）；z ≥ 1 嘅週佔 {100 * pos.mean():.0f}%；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **黃金全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2005） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2006 起） | {pc(bb)} | {tb:+.2f} |", f"| 瑞郎（跨資產） | {pc(bc)} | {tc:+.2f} |", "",
           f"- 金價下一週：z ≥ 1 之後 {pc(G.r[pos == 1].mean())}（{int(pos.sum())} 週）、其餘 {pc(G.r[pos == 0].mean())}",
           f"- 交易關（z ≥ 1 持有一週）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 {pc(l3.sum())}；最近 12 個月 {pc(l12.sum())}",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) 瑞郎：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
