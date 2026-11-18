"""[IDEAS #11104] 假設 R90：EIA 原油庫存公布後首 5 分鐘方向 → 之後 60 分鐘延續。規格同門檻以 IDEAS 預先登記為準（11-18 02:52 UTC），只測一次。
數據：GCS xau/sig/cache/mt5x/CL-OIL_m1（UTC，只讀）。
用法：python3 research/strategy_search/eiaoil_11104.py → EIAOIL_11104.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nqorb5_11102 as N   # noqa: E402  load()

OUT = os.path.join(HERE, "EIAOIL_11104.md")
SPLIT, L3, L12 = "2024-07-01", "2023-11-01", "2025-11-01"


def run(d, weekdays, cost):
    loc = pd.to_datetime(d.t, unit="s", utc=True).dt.tz_convert("America/New_York")
    d = d.assign(day=loc.dt.date.values, m=(loc.dt.hour * 60 + loc.dt.minute).values, wd=loc.dt.dayofweek.values)
    g = d.groupby("day"); D = pd.DataFrame({"h": g.h.max(), "l": g.l.min(), "c": g.c.last()}); pc = D.c.shift(1)
    atr = pd.concat([D.h - D.l, (D.h - pc).abs(), (D.l - pc).abs()], axis=1).max(axis=1).rolling(14).mean().shift(1)
    w = d[d.wd.isin(weekdays) & (d.m >= 630) & (d.m <= 694)]; tr = []
    for day, x in w.groupby("day"):
        k = x[x.m < 635]; r = x[x.m >= 635]
        if len(k) < 4 or r.empty or r.m.iloc[0] != 635 or r.m.iloc[-1] != 694 or k.m.iloc[0] != 630:
            continue
        s = np.sign(k.c.iloc[-1] - k.o.iloc[0]); a = atr.get(day, np.nan)
        if s == 0 or not np.isfinite(a) or a <= 0:
            continue
        tr.append((pd.Timestamp(day), ((r.c.iloc[-1] - r.o.iloc[0]) * s - cost) / a))
    return pd.Series(dict(tr)).sort_index()


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    d = N.load("CL-OIL"); X = run(d, [2], 0.05); X3 = run(d, [2], 0.03); X8 = run(d, [2], 0.08); P = run(d, [0, 1, 3, 4], 0.05)
    A, B = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= L3], X[X.index >= L12]
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = np.sign(A.mean()) == np.sign(B.mean()) and B.mean() >= 0.5 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = P.mean() <= 0.5 * X.mean()
    ok = c1 and c2 and c3 and c4
    pc = lambda v: f"{v:+.3f}R"  # noqa: E731
    out = ["# #11104：假設 R90 EIA 原油庫存公布後延續", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 MT5 CL-OIL 1 分鐘（UTC→美東）；星期三 10:30–10:34 方向 → 10:35 入、11:34 出；R＝美元 ÷ 日線 ATR14；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**星期三（成本 0.05）**", X), ("成本 0.03", X3), ("成本 0.08", X8), ("前半（–2024-06）", A), ("後半（2024-07 起）", B),
                   ("最近 3 年", l3), ("最近 12 個月", l12), ("安慰劑：其他星期同時間", P)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {x.sum():+.1f}R |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 安慰劑：{'✓' if c4 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
