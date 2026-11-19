"""[IDEAS #11080] 假設 R81：維基「Gold」頁瀏覽量異常高 → 之後一週金價偏強。規格同門檻以 IDEAS 預先登記為準（11-17 13:43 UTC），只測一次。
用法：WP_DIR=<暫存 JSON 目錄> python3 research/strategy_search/goldattn_11080.py → GOLDATTN_11080.md"""
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd_1558 as CW   # noqa: E402
import hkctrl_1661 as HC  # noqa: E402

OUT = os.path.join(HERE, "GOLDATTN_11080.md")
CSV = os.path.join(HERE, "..", "macro_data", "wikipedia_pageviews_gold.csv")
WP = os.environ.get("WP_DIR", "/tmp")
COST, SPLIT, END = 0.0005, "2021-01-01", "2026-10-26"


def views():
    if not os.path.exists(CSV):
        it = json.load(open(os.path.join(WP, "wp_Gold.json")))["items"]
        pd.DataFrame({"date": [pd.Timestamp(x["timestamp"][:8]) for x in it], "Gold": [x["views"] for x in it]}).to_csv(CSV, index=False)
    return pd.read_csv(CSV, parse_dates=["date"]).set_index("date").Gold.astype(float)


def weekly(px, v):
    px = px[px.index <= END].dropna(); rows, hist = [], []
    for m in pd.date_range("2015-07-06", END, freq="W-MON"):
        w = v[(v.index >= m - pd.Timedelta(days=7)) & (v.index < m)]
        if len(w) < 7:
            continue
        s = float(w.sum()); prev = [h for d_, h in hist if d_ >= m - pd.Timedelta(weeks=52)]; hist.append((m, s))
        if len(prev) < 50:
            continue
        p0, p1 = px.asof(m - pd.Timedelta(days=1)), px.asof(m + pd.Timedelta(days=6))
        if np.isfinite(p0) and np.isfinite(p1):
            rows.append((m, np.log(s) - np.log(np.median(prev)), p1 / p0 - 1))
    W = pd.DataFrame(rows, columns=["d", "A", "r"]).set_index("d")
    W["hi"] = [float((W.A.iloc[max(0, i - 52):i] < W.A.iloc[i]).mean() >= 0.8) if i >= 52 else np.nan for i in range(len(W))]
    return W[W.index >= "2016-07-01"]


def sl(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.A.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    v = views(); G = weekly(CW.price("stooq:xauusd"), v); S = weekly(CW.price("stooq:xagusd"), v)
    b, t = sl(G); ba, ta = sl(G[G.index < SPLIT]); bb, tb = sl(G[G.index >= SPLIT]); bs, tS = sl(S)
    T = G.dropna(subset=["hi"]); pos = T.hi; X = pos * T.r - COST * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), T.r.values]), X.values, lag=4)
    l3 = X.index >= "2023-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), T.r[l3].values]), X[l3].values, lag=4)
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = a3[0] > 0; c5 = bs > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11080：假設 R81 維基「Gold」頁瀏覽量異常高 → 之後一週金價", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；英文維基真人瀏覽量（CC0）；A 同 #11060；{len(G)} 週（{G.index[0]:%Y-%m}–{G.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（A 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **黃金全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2020） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2021 起） | {pc(bb)} | {tb:+.2f} |", f"| 白銀 | {pc(bs)} | {tS:+.2f} |", "",
           f"- 金價下一週：A 高之後 {pc(T.r[T.hi == 1].mean())}（{int(T.hi.sum())} 週）、其餘 {pc(T.r[T.hi == 0].mean())}",
           f"- 交易關（A 高先持有）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0])}（t {t3[0]:+.2f}）",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) 白銀：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
