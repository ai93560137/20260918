"""[IDEAS #11106] 假設 R92：上海金溢價偏高 → 之後 24 小時倫敦金偏強。規格同門檻以 IDEAS 預先登記為準（11-18 10:32 UTC），只測一次。
數據：上海金交所 Au99.99 每日收盤（本機 LOCAL_DATA_DIR/sge/au9999*.csv，唔入 repo）；XAUUSD 1 分鐘（asia_sweep，Dukascopy ≤2022＋MT5 2023 起）；FRED DEXCHUS。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/sgeprem_11106.py → SGEPREM_11106.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asia_sweep as AS   # noqa: E402

OUT = os.path.join(HERE, "SGEPREM_11106.md")
SGE = os.path.join(os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data"), "sge")
MD = os.path.join(HERE, "..", "macro_data")
SPLIT, L3, L12, COST, SWAP = "2020-01-01", "2023-11-01", "2025-11-01", 0.30, 0.0002


def sge():
    a = pd.concat([pd.read_csv(os.path.join(SGE, f), names=["date", "close"], header=None) for f in ("au9999_old.csv", "au9999.csv") if os.path.exists(os.path.join(SGE, f))])
    a = a[a.date != "date"]; a["close"] = pd.to_numeric(a.close, errors="coerce"); a = a.dropna().drop_duplicates("date")
    return pd.Series(a.close.values, index=pd.to_datetime(a.date)).sort_index()


def main():
    S = sge(); fx = pd.read_csv(os.path.join(MD, "fred_DEXCHUS.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); fx.index = pd.to_datetime(fx.index)
    ds = [AS.load("duka", "2013-06-01", "2022-12-31"), AS.load("mt5", "2023-01-01", "2026-10-31")]
    t = np.concatenate([np.asarray(d["t"]) for d in ds]).astype(np.int64); c = np.concatenate([np.asarray(d["c"]) for d in ds]); h = np.concatenate([np.asarray(d["h"]) for d in ds]); l = np.concatenate([np.asarray(d["l"]) for d in ds])
    px = pd.Series(c, index=pd.to_datetime(t, unit="s")); px = px[~px.index.duplicated()].sort_index()
    day = px.index.normalize(); g = pd.DataFrame({"h": pd.Series(h, index=px.index).groupby(day).max(), "l": pd.Series(l, index=px.index).groupby(day).min(), "c": px.groupby(day).last()})
    atr = pd.concat([g.h - g.l, (g.h - g.c.shift(1)).abs(), (g.l - g.c.shift(1)).abs()], axis=1).max(axis=1).rolling(14).mean().shift(1)
    rows = []
    for d0, sc in S.items():
        p730 = px.asof(d0 + pd.Timedelta(hours=7, minutes=30)); f = fx[fx.index < d0]
        if not len(f) or not np.isfinite(p730):
            continue
        rows.append((d0, sc / (p730 * f.iloc[-1] / 31.1035) - 1))
    P = pd.Series(dict(rows)).sort_index(); z = (P - P.rolling(60).mean().shift(1)) / P.rolling(60).std().shift(1)
    def run(th, cost=COST):  # noqa: E306
        tr = []
        for d0, zz in z.dropna().items():
            if abs(zz) < th:
                continue
            s = 1 if zz > 0 else -1; a = px.asof(d0 + pd.Timedelta(hours=8)); b = px.asof(d0 + pd.Timedelta(days=1, hours=8)); at = atr.get(d0, np.nan)
            if d0 + pd.Timedelta(days=1, hours=8) > px.index[-1] or not (np.isfinite(a) and np.isfinite(b) and np.isfinite(at) and at > 0):
                continue
            n = 3 if d0.dayofweek == 4 else 1
            tr.append((d0, ((b - a) * s - cost - SWAP * a * n) / at))
        return pd.Series(dict(tr)).sort_index()
    X = run(1.0); X5 = run(0.5); X15 = run(1.5)
    A, B = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= L3], X[X.index >= L12]
    ts = lambda x: float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")  # noqa: E731
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = np.sign(A.mean()) == np.sign(B.mean()) and B.mean() >= 0.5 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = X5.mean() > 0 and X15.mean() > 0
    ok = c1 and c2 and c3 and c4
    pc = lambda v: f"{v:+.3f}R"  # noqa: E731
    out = ["# #11106：假設 R92 上海金溢價 → 之後 24 小時倫敦金", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；上海金 Au99.99 收盤 {len(S)} 日（{S.index[0]:%Y-%m}–{S.index[-1]:%Y-%m}，本機，唔入 repo）；溢價中位 {100 * P.median():+.2f}%；z ≥ 1 做多／≤ −1 做淡 XAUUSD 08:00–翌日 08:00 UTC；扣 0.30 美元＋swap 0.02%／晚；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**z 門檻 1（主判）**", X), ("前半（–2019）", A), ("後半（2020 起）", B), ("最近 3 年", l3), ("最近 12 個月", l12), ("z 門檻 0.5", X5), ("z 門檻 1.5", X15),
                   ("只做多（z ≥ 1）", X[z.reindex(X.index) > 0]), ("只做淡（z ≤ −1）", X[z.reindex(X.index) < 0])):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean()) if len(x) else '—'} | {ts(x):+.2f} | {100 * (x > 0).mean() if len(x) else 0:.0f}% | {x.sum():+.1f}R |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 門檻 0.5／1.5：{'✓' if c4 else '✗'}",
            "- 按年：" + "、".join(f"{y} {g_.sum():+.1f}R（{len(g_)}）" for y, g_ in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
