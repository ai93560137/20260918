"""[IDEAS #11072] 假設 R73：比特幣活躍地址 4 週增長快 → 之後一週 BTC 偏強。規格同門檻以 IDEAS 預先登記為準（11-17 13:08 UTC），只測一次。
數據：api.blockchain.info n-unique-addresses（只放本機 LOCAL_DATA_DIR/activeaddr.json，唔入 repo）；Yahoo 日線。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/btcaddr_11072.py → BTCADDR_11072.md"""
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hashrib_11071 as HR  # noqa: E402  px()
import hkctrl_1661 as HC    # noqa: E402

OUT = os.path.join(HERE, "BTCADDR_11072.md")
LOCAL = os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data")
START, END, COST, SPLIT = "2015-01-01", "2026-10-26", 0.0012, "2021-01-01"


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    v = json.load(open(os.path.join(LOCAL, "activeaddr.json")))["values"]
    a = pd.Series([x["y"] for x in v], index=pd.to_datetime([x["x"] for x in v], unit="s").normalize()).sort_index(); a = a[~a.index.duplicated()].asfreq("D").ffill()
    a7 = a.rolling(7).mean(); G = np.log(a7) - np.log(a7.shift(28)); p = HR.px("BTC-USD"); rows = []
    for m in pd.date_range(START, END, freq="W-MON"):
        d1 = m - pd.Timedelta(days=1); hist = G[(G.index <= d1 - pd.Timedelta(days=7)) & (G.index > d1 - pd.Timedelta(weeks=52))].iloc[::7]
        if d1 not in G.index or len(hist) < 40 or not np.isfinite(G[d1]):
            continue
        p0, p1 = p.asof(m), p.asof(m + pd.Timedelta(days=7))
        if np.isfinite(p0) and np.isfinite(p1):
            rows.append((m, float((G[d1] - hist.mean()) / hist.std()), p1 / p0 - 1))
    W = pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d")
    def sl(X):
        b, t = HC.nw(np.column_stack([np.ones(len(X)), X.z.values]), X.r.values, lag=4); return float(b[1]), float(t[1])
    b, t = sl(W); ba, ta = sl(W[W.index < SPLIT]); bb, tb = sl(W[W.index >= SPLIT])
    pos = (W.z > 0).astype(float); X = pos * W.r - COST * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), W.r.values]), X.values, lag=4)
    l3 = X.index >= "2023-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), W.r[l3].values]), X[l3].values, lag=4)
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = a3[0] > 0; ok = c1 and c2 and c3 and c4
    out = ["# #11072：假設 R73 比特幣活躍地址增長 → 之後一週 BTC", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；blockchain.com 每日唯一活躍地址（本機，唔入 repo）；G＝7 日平均 4 週對數變動；z 對之前 52 週；{len(W)} 週（{W.index[0]:%Y-%m}–{W.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2020） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2021 起） | {pc(bb)} | {tb:+.2f} |", "",
           f"- 交易關（z > 0 持有）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0])}（t {t3[0]:+.2f}）",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
