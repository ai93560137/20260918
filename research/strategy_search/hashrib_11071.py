"""[IDEAS #11071] 假設 R72：比特幣礦工投降（算力 30 日平均 < 60 日）期間避開 BTC（Hash Ribbons）。規格同門檻以 IDEAS 預先登記為準（11-17 13:07 UTC），只測一次。
數據：api.blockchain.info 每日算力（條款唔清楚 → 只放本機 LOCAL_DATA_DIR/hashrate.json，唔入 repo）；Yahoo 日線。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/hashrib_11071.py → HASHRIB_11071.md"""
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402
import hkctrl_1661 as HC     # noqa: E402

OUT = os.path.join(HERE, "HASHRIB_11071.md")
LOCAL = os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data")
START, END, COST, SPLIT = "2015-01-01", "2026-10-26", 0.0012, "2021-01-01"


def ribbons():
    v = json.load(open(os.path.join(LOCAL, "hashrate.json")))["values"]
    h = pd.Series([x["y"] for x in v], index=pd.to_datetime([x["x"] for x in v], unit="s").normalize()).sort_index(); h = h[~h.index.duplicated()].asfreq("D").ffill()
    return h.rolling(30).mean(), h.rolling(60).mean()


def px(tk):
    t, c = DR.load(tk); s = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize()); return s[~s.index.duplicated()].sort_index()


def weekly(p, h30, h60):
    rows = []
    for m in pd.date_range(START, END, freq="W-MON"):
        d1 = m - pd.Timedelta(days=1)
        if d1 not in h30.index or not np.isfinite(h60.get(d1, np.nan)):
            continue
        p0, p1 = p.asof(m), p.asof(m + pd.Timedelta(days=7))
        if np.isfinite(p0) and np.isfinite(p1) and m >= p.index[0]:
            rows.append((m, float(h30[d1] >= h60[d1]), p1 / p0 - 1))
    W = pd.DataFrame(rows, columns=["d", "on", "r"]).set_index("d"); W["x"] = W.on * W.r - COST * W.on.diff().abs().fillna(0); return W


def alpha(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.r.values]), W.x.values, lag=4); return float(b[0]), float(t[0])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    h30, h60 = ribbons(); btc = px("BTC-USD"); B = weekly(btc, h30, h60); a, t = alpha(B); aA, tA = alpha(B[B.index < SPLIT]); aB, tB = alpha(B[B.index >= SPLIT])
    a3, t3 = alpha(B[B.index >= "2023-11-01"]); E = weekly(px("ETH-USD"), h30, h60); E = E[E.index >= "2016-01-01"]; ae, te = alpha(E)
    cap, norm = B.r[B.on == 0], B.r[B.on == 1]
    cross = ((h30 >= h60) & (h30.shift(1) < h60.shift(1))); ev = cross[cross].index; ev = ev[(ev >= START) & (ev <= pd.Timestamp(END) - pd.Timedelta(days=60))]
    er = pd.Series({d: btc.asof(d + pd.Timedelta(days=60)) / btc.asof(d) - 1 for d in ev}); base = float((btc.shift(-60) / btc - 1)[(btc.index >= START)].mean())
    c1 = a > 0 and t >= 2.5; c2 = cap.mean() < norm.mean(); c3 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c4 = a3 > 0; c5 = ae > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11071：假設 R72 比特幣礦工投降期間避開 BTC（Hash Ribbons）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；blockchain.com 每日算力（本機，唔入 repo）；H30 < H60 就空倉；{len(B)} 週（{B.index[0]:%Y-%m}–{B.index[-1]:%Y-%m}）；投降週佔 {100 * (1 - B.on.mean()):.0f}%；只讀研究，只測一次", "",
           f"- BTC 下一週：投降中 {pc(cap.mean())}（{len(cap)} 週）、其餘 {pc(norm.mean())}（{len(norm)} 週）", "",
           "| 檢驗 | alpha 每週 | t |", "|---|---|---|",
           f"| **BTC 全期** | {pc(a)} | {t:+.2f} |", f"| 前半（–2020） | {pc(aA)} | {tA:+.2f} |", f"| 後半（2021 起） | {pc(aB)} | {tB:+.2f} |", f"| 最近 3 年 | {pc(a3)} | {t3:+.2f} |", f"| ETH（同一訊號） | {pc(ae)} | {te:+.2f} |", "",
           f"- 只報：事件版（H30 上穿 H60）{len(er)} 次，之後 60 日 BTC 平均 {pc(er.mean())}（平常 60 日 {pc(base)}）",
           f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 投降週較差：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) ETH：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
