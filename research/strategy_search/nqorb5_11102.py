"""[IDEAS #11102] 假設 R89：納指美股開市首 5 分鐘方向（Zarattini & Aziz 2023）。規格同門檻以 IDEAS 預先登記為準（11-18 02:45 UTC），只測一次。
數據：GCS xau/sig/cache/mt5x/<SYM>_m1（UTC，只讀）。
用法：python3 research/strategy_search/nqorb5_11102.py → NQORB5_11102.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM   # noqa: E402

OUT = os.path.join(HERE, "NQORB5_11102.md")
SPLIT, L3, L12 = "2024-07-01", "2023-11-01", "2025-11-01"


def load(sym):
    parts = [FM.DC.get(f"mt5x/{sym}_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]; parts = [p for p in parts if p is not None]
    t = np.concatenate([p["t"] for p in parts]).astype(np.int64); g = lambda k: np.concatenate([p[k] for p in parts]).astype(float)  # noqa: E731
    d = pd.DataFrame({"t": t, "o": g("o"), "h": g("h"), "l": g("l"), "c": g("c")}).drop_duplicates("t").sort_values("t")
    return d


def sim(d, tz, open_hm, exit_hm, cost):
    loc = pd.to_datetime(d.t, unit="s", utc=True).dt.tz_convert(tz); d = d.assign(day=loc.dt.date.values, m=(loc.dt.hour * 60 + loc.dt.minute).values, wd=loc.dt.dayofweek.values)
    o0 = open_hm[0] * 60 + open_hm[1]; x0 = exit_hm[0] * 60 + exit_hm[1]; tr = []
    for day, g in d[(d.wd < 5) & (d.m >= o0) & (d.m <= x0)].groupby("day"):
        orb = g[g.m < o0 + 5]; rest = g[g.m >= o0 + 5]
        if len(orb) < 4 or rest.empty or rest.m.iloc[0] != o0 + 5:
            continue
        s = np.sign(orb.c.iloc[-1] - orb.o.iloc[0])
        if s == 0:
            continue
        e = rest.o.iloc[0]; stop = orb.l.min() if s > 0 else orb.h.max(); px = None
        for r in rest.itertuples():
            if (s > 0 and r.l <= stop) or (s < 0 and r.h >= stop):
                px = min(r.o, stop) if s > 0 else max(r.o, stop); break
        if px is None:
            px = rest.c.iloc[-1]
        tr.append((pd.Timestamp(day), (px - e) * s - cost))
    return pd.Series(dict(tr)).sort_index()


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    nq = load("NAS100"); R = {c: sim(nq, "America/New_York", (9, 30), (15, 59), c) for c in (1.0, 1.5, 2.3)}; X = R[2.3]
    A, B = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= L3], X[X.index >= L12]
    G = sim(load("GER40"), "America/New_York", (3, 0), (14, 59), 1.5); U = sim(load("UK100"), "Europe/London", (8, 0), (16, 29), 1.5)
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = np.sign(A.mean()) == np.sign(B.mean()) and B.mean() >= 0.5 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = G.mean() > 0 or U.mean() > 0
    ok = c1 and c2 and c3 and c4
    out = ["# #11102：假設 R89 納指美股開市首 5 分鐘方向", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 MT5 1 分鐘（UTC→美東）{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；入場 09:35、止蝕開市 K 另一端、15:59 平；損益＝指數點；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**納指 成本 2.3（主判）**", X), ("成本 1.5", R[1.5]), ("成本 1.0", R[1.0]), ("前半（–2024-06）", A), ("後半（2024-07 起）", B),
                   ("最近 3 年", l3), ("最近 12 個月", l12), ("GER40（1.5）", G), ("UK100（1.5）", U)):
        out.append(f"| {lab} | {len(x)} | {x.mean():+.2f} 點 | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {x.sum():+,.0f} 點 |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 跨市場：{'✓' if c4 else '✗'}",
            "- 按年（2.3）：" + "、".join(f"{y} {g.sum():+,.0f}（{len(g)}）" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
