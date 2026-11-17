"""[IDEAS #11079] 假設 R80：USDT 一週大量增發 → 之後一週比特幣偏強。規格同門檻以 IDEAS 預先登記為準（11-17 13:36 UTC），只測一次。
數據：stablecoins.llama.fi/stablecoin/1（只放本機 LOCAL_DATA_DIR/usdt.json，唔入 repo）；Yahoo 日線。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/usdt_11079.py → USDT_11079.md"""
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

OUT = os.path.join(HERE, "USDT_11079.md")
LOCAL = os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data")
START, END, COST, SPLIT = "2019-06-01", "2026-10-26", 0.0012, "2023-01-01"


def supply():
    t = json.load(open(os.path.join(LOCAL, "usdt.json")))["tokens"]
    s = pd.Series([x["circulating"]["peggedUSD"] for x in t], index=pd.to_datetime([x["date"] for x in t], unit="s").normalize()).sort_index()
    s = s[~s.index.duplicated()]; return s[s.index >= "2018-06-01"].asfreq("D").ffill()


def weekly(p, s):
    G = np.log(s) - np.log(s.shift(7)); rows = []
    for m in pd.date_range(START, END, freq="W-MON"):
        d1 = m - pd.Timedelta(days=1); hist = G[(G.index < d1) & (G.index >= d1 - pd.Timedelta(weeks=52))].iloc[::-7]
        if d1 not in G.index or len(hist) < 45 or not np.isfinite(G[d1]):
            continue
        p0, p1 = p.asof(m), p.asof(m + pd.Timedelta(days=7))
        if np.isfinite(p0) and np.isfinite(p1):
            rows.append((m, float((G[d1] - hist.mean()) / hist.std()), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d")


def sl(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    s = supply(); B = weekly(HR.px("BTC-USD"), s); E = weekly(HR.px("ETH-USD"), s)
    b, t = sl(B); ba, ta = sl(B[B.index < SPLIT]); bb, tb = sl(B[B.index >= SPLIT]); be, te = sl(E)
    pos = (B.z > 0).astype(float); X = pos * B.r - COST * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), B.r.values]), X.values, lag=4)
    l3 = X.index >= "2023-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), B.r[l3].values]), X[l3].values, lag=4)
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = a3[0] > 0; c5 = be > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11079：假設 R80 USDT 一週大量增發 → 之後一週比特幣", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；DefiLlama USDT 每日流通量（本機，唔入 repo）；G＝7 日對數變動；z 對之前 52 週；{len(B)} 週（{B.index[0]:%Y-%m}–{B.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **BTC 全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2022） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2023 起） | {pc(bb)} | {tb:+.2f} |", f"| ETH | {pc(be)} | {te:+.2f} |", "",
           f"- 交易關（z > 0 持有）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0])}（t {t3[0]:+.2f}）",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) ETH：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
