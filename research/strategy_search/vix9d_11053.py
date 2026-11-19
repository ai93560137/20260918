"""[IDEAS #11053] 假設 R54：VIX 短端倒掛之後 5 日標普偏強。規格同門檻以 IDEAS 預先登記為準（11-17 12:36 UTC），只測一次。
用法：python3 research/strategy_search/vix9d_11053.py → VIX9D_11053.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H  # noqa: E402

OUT = os.path.join(HERE, "VIX9D_11053.md")
START, END, TC, SPLIT, HOLD = "2011-02-01", "2026-10-31", 0.0002, "2019-01-01", 5


def tri(tk):
    c, dv = H.fetch(tk); d = dv.reindex(c.index).fillna(0) if len(dv) else 0; r = (c + d) / c.shift(1) - 1; return (1 + r.fillna(0)).cumprod()


def events(thr, px):
    v9, _ = H.fetch("^VIX9D"); v, _ = H.fetch("^VIX"); q = (v9 / v).dropna(); q = q[(q.index >= START) & (q.index <= END)]
    out, last = {}, None; idx = px.index
    for i in range(1, len(q)):
        t = q.index[i]
        if not (q.iloc[i] >= thr and q.iloc[i - 1] < thr):
            continue
        k = idx.searchsorted(t, side="right")   # 翌日收市入
        if k + HOLD >= len(idx) or (last is not None and k - last <= HOLD):
            continue
        out[t] = px.iloc[k + HOLD] / px.iloc[k] - 1 - TC; last = k
    return pd.Series(out, dtype=float)


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    spy, qqq = tri("SPY"), tri("QQQ"); X = events(1.10, spy); XQ = events(1.10, qqq); X5 = events(1.05, spy)
    base = float(spy[(spy.index >= START) & (spy.index <= END)].pct_change().mean() * HOLD)
    a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    c1 = len(X) >= 30 and X.mean() > 0 and ts(X) >= 2.5; c2 = X.mean() - base > 0; c3 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean()
    c4 = l3.sum() > 0 and (len(l12) == 0 or l12.sum() >= 0); c5 = XQ.mean() > 0; c6 = X5.mean() > 0; ok = c1 and c2 and c3 and c4 and c5 and c6
    out = ["# #11053：假設 R54 VIX 短端倒掛之後 5 日標普", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；事件＝VIX9D÷VIX 新升穿 1.10；翌日收市買 SPY（總回報）持 5 日；扣 0.02%；{START[:7]}–{END[:7]}；隨便 5 日平均 {pc(base)}；只讀研究，只測一次", "",
           "| 組 | 次數 | 每次淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**SPY 門檻 1.10**", X), ("前半（–2018）", a), ("後半（2019 起）", b), ("最近 3 年", l3), ("最近 12 個月", l12), ("QQQ", XQ), ("SPY 門檻 1.05", X5)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean()) if len(x) else '—'} | {ts(x):+.2f} | {100 * (x > 0).mean() if len(x) else 0:.0f}% | {pc(x.sum())} |")
    out += ["", f"- 減隨便 5 日：{pc(X.mean() - base)}",
            f"- (1) ≥ 30 次、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 高過隨便 5 日：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) QQQ：{'✓' if c5 else '✗'}；(6) 門檻 1.05：{'✓' if c6 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
