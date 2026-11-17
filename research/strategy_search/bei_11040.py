"""[IDEAS #11040] 假設 R41：通脹預期上升 → 之後一個月黃金、白銀偏強。規格同門檻以 IDEAS 預先登記為準（11-17 12:05 UTC），只測一次。
用法：python3 research/strategy_search/bei_11040.py → BEI_11040.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd_1558 as CW   # noqa: E402  price()
import hkctrl_1661 as HC  # noqa: E402  nw

OUT = os.path.join(HERE, "BEI_11040.md")
START, END, TC, SPLIT = "2003-07-01", "2026-10-31", 0.0005, "2015-01-01"


def bei():
    y = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_T10YIE.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); y.index = pd.to_datetime(y.index); return y


def run(px, delay=0):
    """每月尾 S；入場＝月尾後第 delay 個交易日收市，出場＝下個月尾後第 delay 個交易日收市。"""
    b = bei(); px = px[(px.index <= END)].dropna(); d = pd.concat([px.rename("p"), b.rename("b")], axis=1).ffill(limit=5).dropna()
    S = d.b - d.b.shift(21); me = d.groupby(d.index.to_period("M")).tail(1).index; rows = []
    for i in range(len(me) - 1):
        t0, t1 = me[i], me[i + 1]; k0, k1 = d.index.get_loc(t0) + delay, d.index.get_loc(t1) + delay
        if k1 >= len(d) or not np.isfinite(S.loc[t0]) or t0 < pd.Timestamp(START):
            continue
        rows.append((t1, S.loc[t0], d.p.iloc[k1] / d.p.iloc[k0] - 1))
    R = pd.DataFrame(rows, columns=["t", "S", "r"]).set_index("t"); pos = (R.S > 0).astype(float)
    R["x"] = pos * R.r - TC * pos.diff().abs().fillna(0); return R


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    g = CW.price("stooq:xauusd"); s = CW.price("stooq:xagusd")
    R = run(g); up, dn = R.r[R.S > 0], R.r[R.S <= 0]; tw = welch(up, dn)
    bb, tt = HC.nw(np.column_stack([np.ones(len(R)), R.r.values]), R.x.values, lag=3)
    A, B = R[R.index < SPLIT], R[R.index >= SPLIT]; dA = A.r[A.S > 0].mean() - A.r[A.S <= 0].mean(); dB = B.r[B.S > 0].mean() - B.r[B.S <= 0].mean()
    l3, l12 = R[R.index >= "2023-11-01"].x, R[R.index >= "2025-11-01"].x
    RS = run(s); dS = RS.r[RS.S > 0].mean() - RS.r[RS.S <= 0].mean(); R5 = run(g, 5); d5 = R5.r[R5.S > 0].mean() - R5.r[R5.S <= 0].mean()
    c1 = bb[0] > 0 and tt[0] >= 2.5; c2 = tw >= 2.5; c3 = dA > 0 and dB > 0 and dB >= 0.8 * dA; c4 = l3.sum() > 0 and l12.sum() > 0; c5 = dS > 0; c6 = d5 > 0
    ok = c1 and c2 and c3 and c4 and c5 and c6
    out = ["# #11040：假設 R41 通脹預期上升 → 之後一個月黃金、白銀偏強", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；S＝10 年盈虧平衡通脹率（FRED T10YIE）21 日變動；月尾 S > 0 → 下個月持有黃金；扣 0.05%；{R.index[0]:%Y-%m}–{R.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 組 | 月數 | 黃金下個月平均 | 為正 |", "|---|---|---|---|",
           f"| S > 0 之後 | {len(up)} | {pc(up.mean())} | {100 * (up > 0).mean():.0f}% |", f"| S ≤ 0 之後 | {len(dn)} | {pc(dn.mean())} | {100 * (dn > 0).mean():.0f}% |", "",
           f"- 差 {pc(up.mean() - dn.mean())}（Welch t {tw:+.2f}）；前半差 {pc(dA)}、後半差 {pc(dB)}",
           f"- 策略對持有黃金：alpha 年化 {pc(bb[0] * 12)}（t {tt[0]:+.2f}）、beta {bb[1]:+.2f}",
           f"- 最近 3 年策略 {pc(l3.sum())}（持有 {pc(R[R.index >= '2023-11-01'].r.sum())}）；最近 12 個月策略 {pc(l12.sum())}（持有 {pc(R[R.index >= '2025-11-01'].r.sum())}）",
           f"- 白銀差 {pc(dS)}（Welch t {welch(RS.r[RS.S > 0], RS.r[RS.S <= 0]):+.2f}）；遲 5 日入場黃金差 {pc(d5)}",
           f"- 只報做空腳（S ≤ 0 沽黃金）：平均 {pc(-dn.mean())}",
           f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) Welch ≥ 2.5：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 最近 3 年／12 個月：{'✓' if c4 else '✗'}；(5) 白銀：{'✓' if c5 else '✗'}；(6) 遲 5 日：{'✓' if c6 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
