"""[IDEAS #11081] 假設 R82：Deribit DVOL 一週急升 → 下一週 BTC 反彈。規格同門檻以 IDEAS 預先登記為準（11-17 14:44 UTC），只測一次。
數據：Deribit DVOL（本機 LOCAL_DATA_DIR/deribit_dvol_{BTC,ETH}.csv，唔入 repo）；Yahoo 日線。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/dvolshock_11081.py → DVOLSHOCK_11081.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hashrib_11071 as HR  # noqa: E402  px()
import hkctrl_1661 as HC    # noqa: E402

OUT = os.path.join(HERE, "DVOLSHOCK_11081.md")
LOCAL = os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data")
START, END, SPLIT = "2022-03-01", "2026-10-26", "2024-07-01"


def weekly(ccy, tk):
    v = pd.read_csv(os.path.join(LOCAL, f"deribit_dvol_{ccy}.csv"), parse_dates=["date"]).set_index("date").dvol.astype(float)
    v = v[~v.index.duplicated()].asfreq("D").ffill(); S = np.log(v) - np.log(v.shift(7)); p = HR.px(tk); rows = []
    for m in pd.date_range(START, END, freq="W-MON"):
        d1 = m - pd.Timedelta(days=1); hist = S[(S.index < d1) & (S.index >= d1 - pd.Timedelta(weeks=52))].iloc[::-7]
        if d1 not in S.index or len(hist) < 45 or not np.isfinite(S[d1]):
            continue
        p0, p1 = p.asof(m), p.asof(m + pd.Timedelta(days=7))
        if np.isfinite(p0) and np.isfinite(p1):
            rows.append((m, float((S[d1] - hist.mean()) / hist.std()), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d")


def sl(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    B = weekly("BTC", "BTC-USD"); E = weekly("ETH", "ETH-USD")
    b, t = sl(B); ba, ta = sl(B[B.index < SPLIT]); bb, tb = sl(B[B.index >= SPLIT]); b3, t3 = sl(B[B.index >= "2023-11-01"]); be, te = sl(E)
    ev = B.r[B.z >= 2]
    c1 = b > 0 and t >= 2.5; c2 = len(ev) >= 10 and ev.mean() > B.r.mean(); c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = b3 > 0; c5 = be > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11081：假設 R82 比特幣 DVOL 一週急升 → 下一週反彈", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Deribit DVOL（本機，唔入 repo）；S＝DVOL 7 日對數變動；z 對之前 52 週；{len(B)} 週（{B.index[0]:%Y-%m}–{B.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **BTC 全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2024-06） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2024-07 起） | {pc(bb)} | {tb:+.2f} |", f"| 最近 3 年 | {pc(b3)} | {t3:+.2f} |", f"| ETH（自己 DVOL） | {pc(be)} | {te:+.2f} |", "",
           f"- 事件（z ≥ 2）：{len(ev)} 次，之後一週 BTC 平均 {pc(ev.mean()) if len(ev) else '—'}（全期每週平均 {pc(B.r.mean())}）",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 事件：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) ETH：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
