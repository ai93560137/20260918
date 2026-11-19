"""[IDEAS #11064] 假設 R65：股票期權認沽認購比率高（散戶恐慌）→ 之後一週標普偏強。規格同門檻以 IDEAS 預先登記為準（11-17 12:55 UTC），只測一次。
數據：CBOE 歷史 CSV equitypc.csv（2006-11–2019-10）＋每日統計 JSON（2019-10 起）；只放本機 CBOE_DIR，唔入 repo。Yahoo 日線。
用法：CBOE_DIR=<本機目錄，入面有 equitypc.csv 同 daily/*.json> python3 research/strategy_search/pcratio_11064.py → PCRATIO_11064.md"""
import datetime as dt
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "PCRATIO_11064.md")
CB = os.environ.get("CBOE_DIR", "/tmp/cboe")
START, END, TC, SPLIT = "2007-11-01", "2026-10-31", 0.0002, "2017-01-01"


def pcr():
    h = pd.read_csv(os.path.join(CB, "equitypc.csv"), skiprows=2); h.columns = [c.strip() for c in h.columns]
    h = pd.Series(pd.to_numeric(h["P/C Ratio"], errors="coerce").values, index=pd.to_datetime(h["DATE"].astype(str).str.strip(), format="mixed", errors="coerce")).dropna()
    rows = {}
    for f in glob.glob(os.path.join(CB, "daily", "*.json")):
        v = json.load(open(f)).get("equity_pc")
        if v not in (None, ""):
            rows[pd.Timestamp(os.path.basename(f)[:10])] = float(v)
    d = pd.Series(rows).sort_index(); d = d[d.index > h.index.max()]
    return pd.concat([h, d]).sort_index(), h, d


def weekly(px, P):
    p5 = P.rolling(5).mean(); z = (p5 - P.rolling(252).mean()) / P.rolling(252).std(); px = px[px.index <= END].dropna(); rows = []
    for f in pd.date_range(START, END, freq="W-FRI"):
        zz = z[z.index <= f]
        if not len(zz) or not np.isfinite(zz.iloc[-1]) or (f - zz.index[-1]).days > 4:
            continue
        p0, p1 = px.asof(f), px.asof(f + pd.Timedelta(days=7))
        if f + pd.Timedelta(days=7) > pd.Timestamp(END) or not (np.isfinite(p0) and np.isfinite(p1)):
            continue
        rows.append((f, float(zz.iloc[-1]), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d")


def slope(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    P, h, d = pcr(); sp = PM.series("^SP500TR"); W = weekly(sp, P)
    b, t = slope(W); A, B = W[W.index < SPLIT], W[W.index >= SPLIT]; ba, ta = slope(A); bb, tb = slope(B); bn, tn = slope(weekly(PM.series("^NDX"), P))
    pos = (W.z >= 0).astype(float); X = pos * W.r - TC * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), W.r.values]), X.values, lag=4)
    l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), W.r[l3].values]), X[l3].values, lag=4)
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = a3[0] > 0 and X[l12].sum() >= W.r[l12].sum() - 0.03; c5 = bn > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11064：假設 R65 股票期權認沽認購比率高 → 之後一週標普偏強", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；CBOE 股票認沽認購比率（本機，唔入 repo）：歷史 CSV {h.index.min():%Y-%m-%d}–{h.index.max():%Y-%m-%d}（{len(h)} 日）＋每日 JSON {d.index.min():%Y-%m-%d}–{d.index.max():%Y-%m-%d}（{len(d)} 日）",
           f"- 駁接核對（兩段冇重疊日子）：CSV 最後 60 日平均 {h.iloc[-60:].mean():.3f}、JSON 頭 60 日平均 {d.iloc[:60].mean():.3f}",
           f"- z＝5 日平均對之前 252 日；{len(W)} 週（{W.index[0]:%Y-%m}–{W.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **標普全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2016） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2017 起） | {pc(bb)} | {tb:+.2f} |", f"| 納指 100 | {pc(bn)} | {tn:+.2f} |", "",
           f"- 交易關（z ≥ 0 先持有）：持倉週佔 {100 * pos.mean():.0f}%；alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0])}（t {t3[0]:+.2f}）；最近 12 個月 策略 {pc(X[l12].sum())}、持有 {pc(W.r[l12].sum())}",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) 納指：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
