"""[IDEAS #11084] 假設 R85：蛇蟠陣「3 日通道反手、永遠在場」搬去黃金。規格同門檻以 IDEAS 預先登記為準（11-17 18:29 UTC），只測一次。
數據：Dukascopy XAUUSD 1 分鐘（asia_sweep.load）；XAGUSD 用券商 MT5 1 分鐘（fixmin_1700.DC，2022 起）。
用法：python3 research/strategy_search/snakegold_11084.py → SNAKEGOLD_11084.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asia_sweep as AS    # noqa: E402
import fixmin_1700 as FM   # noqa: E402

OUT = os.path.join(HERE, "SNAKEGOLD_11084.md")
START, END, SPLIT = "2010-01-01", "2026-10-31", "2018-01-01"


def daily(t, o, h, l, c):
    day = t // 86400; u, idx = np.unique(day, return_index=True); ends = np.r_[idx[1:], len(t)]
    D = pd.DataFrame({"d": u, "h": [h[a:b].max() for a, b in zip(idx, ends)], "l": [l[a:b].min() for a, b in zip(idx, ends)], "c": [c[b - 1] for b in ends], "n": ends - idx})
    D = D[D.n >= 300].reset_index(drop=True); pc = D.c.shift(1)
    D["atr"] = pd.concat([D.h - D.l, (D.h - pc).abs(), (D.l - pc).abs()], axis=1).max(axis=1).rolling(14).mean().shift(1)
    return D


def sim(t, o, h, l, c, N, cost, late=False):
    D = daily(t, o, h, l, c); D["hi"] = D.h.rolling(N).max().shift(1); D["lo"] = D.l.rolling(N).min().shift(1)
    info = {int(r.d): (r.hi, r.lo, r.atr) for r in D.itertuples() if np.isfinite(r.hi) and np.isfinite(r.atr)}
    day = t // 86400; pos, entry, eatr, etime = 0, 0.0, 0.0, 0; trades = []; pending = 0
    for i in range(len(t)):
        dd = int(day[i]); x = info.get(dd)
        if pending and late:                       # 遲 1 分鐘：用呢一分鐘開市價成交
            px = o[i]
            if pos:
                trades.append((etime, (px - entry) * pos / eatr - cost / eatr))
            pos, entry, eatr, etime = pending, px, x[2] if x else eatr, int(t[i]); pending = 0
        if x is None:
            continue
        hi, lo, atr = x; up = h[i] >= hi and pos != 1; dn = l[i] <= lo and pos != -1
        if up and dn:
            continue
        if up or dn:
            new = 1 if up else -1
            if late:
                pending = new; continue
            px = max(o[i], hi) if up else min(o[i], lo)   # 跳空就用開市價
            if pos:
                trades.append((etime, (px - entry) * pos / eatr - cost / eatr))
            pos, entry, eatr, etime = new, px, atr, int(t[i])
    T = pd.Series(dict(trades)) if trades else pd.Series(dtype=float); T.index = pd.to_datetime(T.index, unit="s")
    return T[(T.index >= START) & (T.index <= END)]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def silver():
    parts = [FM.DC.get(f"mt5x/XAGUSD_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]; parts = [p for p in parts if p is not None]
    g = lambda k: np.concatenate([p[k] for p in parts]).astype(float)  # noqa: E731
    t = np.concatenate([p["t"] for p in parts]).astype(np.int64); o_, h_, l_, c_ = g("o"), g("h"), g("l"), g("c"); k = np.argsort(t, kind="stable"); t, o_, h_, l_, c_ = t[k], o_[k], h_[k], l_[k], c_[k]
    u = np.r_[True, np.diff(t) > 0]; return t[u], o_[u], h_[u], l_[u], c_[u]


def main():
    pc = lambda v: f"{v:+.3f}R"  # noqa: E731
    # 11-17 修正：第一次跑用 Dukascopy 到 2026，但佢 2023–2025 幾乎冇數據；repo 慣例（obs_rerun_strict.py）係 Dukascopy 到 2022、2023 起用券商 MT5。照慣例駁埋重跑，門檻冇改
    ds = [AS.load("duka", "2010-01-01", "2022-12-31"), AS.load("mt5", "2023-01-01", "2026-10-30")]
    t, o, h, l, c = (np.concatenate([np.asarray(d[k]) for d in ds]) for k in ("t", "o", "h", "l", "c")); t = t.astype(np.int64)
    X = sim(t, o, h, l, c, 3, 0.50); A, B = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    NB = {n: sim(t, o, h, l, c, n, 0.50) for n in (2, 4, 5)}; XL = sim(t, o, h, l, c, 3, 0.50, late=True)
    st, so, sh_, sl_, sc = silver(); XS = sim(st, so, sh_, sl_, sc, 3, 0.05)   # 白銀成本按價比例（約 0.05 美元）
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = A.mean() > 0 and B.mean() > 0 and B.mean() >= 0.8 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0
    c4 = all(v.mean() > 0 for v in NB.values()); c5 = XL.mean() > 0; c6 = XS.mean() > 0; ok = c1 and c2 and c3 and c4 and c5 and c6
    out = ["# #11084：假設 R85 蛇蟠 3 日通道反手、永遠在場 → 黃金", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；XAUUSD 1 分鐘觸價成交（Dukascopy 2010–2022＋券商 MT5 2023 起，repo 慣例；第一次跑只用 Dukascopy，2023–25 有缺口，修正後重跑、門檻冇改）（跳空用開市價）；每次反手扣 0.50 美元；R＝美元 ÷ 入場時日線 ATR14；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    rows = [("**N=3 全期**", X), ("前半（–2017）", A), ("後半（2018 起）", B), ("最近 3 年", l3), ("最近 12 個月", l12)] + [(f"N={n}", v) for n, v in NB.items()] + [("N=3 遲 1 分鐘成交", XL), ("XAGUSD N=3（MT5，2022 起）", XS)]
    for lab, x in rows:
        out.append(f"| {lab} | {len(x)} | {pc(x.mean()) if len(x) else '—'} | {ts(x):+.2f} | {100 * (x > 0).mean() if len(x) else 0:.0f}% | {x.sum():+.1f}R |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) N=2/4/5：{'✓' if c4 else '✗'}；(5) 遲 1 分鐘：{'✓' if c5 else '✗'}；(6) 白銀：{'✓' if c6 else '✗'}",
            "- 按年合計：" + "、".join(f"{y} {g.sum():+.1f}R（{len(g)}）" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
