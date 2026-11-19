"""[IDEAS #11114] 日內時段週期性（Heston, Korajczyk & Sadka 2010）：同一個 UTC 半小時格過去 20 個交易日平均回報 → 今日同一格方向。
規格、成本、門檻以 IDEAS #11114 預先登記為準（11-19 15:17 UTC），只測一次。
用法：python3 research/strategy_search/periodic_11114.py → PERIODIC_11114.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "PERIODIC_11114.md")
LOOK, MINP = 20, 15
END = pd.Timestamp("2026-11-01")


def gold():
    import asia_sweep as A
    xs = []
    for src, a, b in (("duka", "2015-01-01", "2022-12-31"), ("mt5", "2023-01-01", "2026-10-31")):
        d = A.load(src, a, b); xs.append(pd.Series(np.asarray(d["c"], float), index=pd.to_datetime(np.asarray(d["t"]).astype(np.int64), unit="s")))
    return pd.concat(xs)


def nas():
    import nqorb5_11102 as N
    d = N.load("NAS100"); return pd.Series(d.c.values, index=pd.to_datetime(d.t.values, unit="s"))


def hsi():
    import volspike_11094 as V
    d = V.load("m"); s = pd.Series(d.close.values, index=d.index - pd.Timedelta(hours=8)); return s


def bins(c):
    c = c[~c.index.duplicated()].sort_index(); c = c[c.index < END]
    b = c.groupby(c.index.floor("30min")).last(); prev = b.shift(1); ok = (b.index.to_series().diff() == pd.Timedelta("30min")).values
    r = (b / prev - 1)[ok]; p0 = prev[ok]
    df = pd.DataFrame({"r": r, "p0": p0}); df["day"] = df.index.normalize(); df["slot"] = df.index.hour * 2 + df.index.minute // 30
    return df


def run(df, cost):
    R = df.pivot_table(index="day", columns="slot", values="r"); P = df.pivot_table(index="day", columns="slot", values="p0")
    m = R.rolling(LOOK, min_periods=MINP).mean().shift(1); s = R.rolling(LOOK, min_periods=MINP).std().shift(1); n = R.rolling(LOOK, min_periods=MINP).count().shift(1)
    tt = m / s * np.sqrt(n); sg = np.sign(m); ok = R.notna() & sg.notna() & (sg != 0)
    gross = (sg * R)[ok]; net = gross - cost / P
    out = {}
    for lab, mask in (("A", ok), ("B", ok & (tt.abs() >= 2))):
        x = net[mask].stack().dropna(); g = gross[mask].stack().reindex(x.index); sgn = sg[mask].stack().reindex(x.index)
        idx = [d + pd.Timedelta(minutes=30 * k) for d, k in x.index]; x.index = idx; g.index = idx; sgn.index = idx
        out[lab] = (x.sort_index(), g.sort_index(), sgn.sort_index())
    return out


def st(x):
    n = len(x)
    if n < 3:
        return dict(n=n, mean=float("nan"), t=float("nan"), p=1.0)
    from scipy.stats import t as T
    t = float(x.mean() / x.std(ddof=1) * np.sqrt(n)); return dict(n=n, mean=float(x.mean()), t=t, p=float(2 * T.sf(abs(t), n - 1)))


def main():
    M = {"XAUUSD": (gold, 0.5), "NAS100": (nas, 2.3), "HSI": (hsi, 3.0)}; res = {}
    for k, (fn, cost) in M.items():
        res[k] = run(bins(fn()), cost); print(k, flush=True)
    L = ["# #11114：日內時段週期性（Heston, Korajczyk & Sadka 2010）", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；UTC 半小時格；訊號＝同格過去 {LOOK} 個交易日平均回報（最少 {MINP} 日）；持有一格；成本黃金 0.5 美元、NAS100 2.3 點、恒指 3 點每次來回；只讀研究，只測一次", "",
         "| 市場 | 規則 | 次數（由） | 每次淨 | t | 未扣成本每次 | 前半／後半 | 最近 12 個月合計 | 最近 3 年合計 | 只做多／只做空 每次淨 | Holm（6 格） |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    rows = []
    for k in M:
        for lab in ("A", "B"):
            x, g, sg = res[k][lab]; s = st(x); mid = x.index[len(x) // 2] if len(x) else None
            a, b = x[x.index < mid].mean(), x[x.index >= mid].mean(); l12 = x[x.index >= "2025-11-01"].sum(); l3 = x[x.index >= "2023-11-01"].sum()
            rows.append((k, lab, x, g, sg, s, a, b, l12, l3))
    ps = [r[5]["p"] for r in rows]; order = np.argsort(ps); holm = [False] * len(ps)
    for j, i in enumerate(order):
        if ps[i] <= 0.05 / (len(ps) - j):
            holm[i] = True
        else:
            break
    for (k, lab, x, g, sg, s, a, b, l12, l3), h in zip(rows, holm):
        L.append(f"| {k} | {lab} | {s['n']:,}（{x.index[0]:%Y-%m}） | {1e4 * s['mean']:+.2f}bp | {s['t']:+.2f} | {1e4 * g.mean():+.2f}bp | {1e4 * a:+.2f}／{1e4 * b:+.2f}bp | {100 * l12:+.1f}% | {100 * l3:+.1f}% | "
                 f"{1e4 * x[sg > 0].mean():+.2f}／{1e4 * x[sg < 0].mean():+.2f}bp | {'✓' if h else '✗'} |")
    L += ["", "## 判決（預先登記）", ""]
    R = {(r[0], r[1]): r for r in rows}
    for lab in ("A", "B"):
        k, _, x, g, sg, s, a, b, l12, l3 = R[("XAUUSD", lab)]
        main_ok = s["mean"] > 0 and s["t"] >= 2.5 and np.sign(a) == np.sign(b) and l12 > 0 and l3 > 0
        rep = [m for m in ("NAS100", "HSI") if R[(m, lab)][5]["mean"] > 0 and R[(m, lab)][5]["t"] >= 2]
        v = "✅ 合格（仍要紙上前向）" if main_ok and rep else ("🟡 觀察級（黃金過、複製唔過）" if main_ok else "❌ 唔過")
        L.append(f"- 規則 {lab}：黃金主判 {'✓' if main_ok else '✗'}（t {s['t']:+.2f}）；跨市場複製 {('、'.join(rep)) if rep else '冇'} → **{v}**")
    L += ["", "## 描述：黃金按時段（規則 A，每次淨 bp；只描述唔改判）", "", "| 時段（UTC） | 次數 | 每次淨 | 未扣成本 | t |", "|---|---|---|---|---|"]
    x, g, _ = res["XAUUSD"]["A"]
    for nm, h0, h1 in (("亞洲 23–07", 23, 7), ("歐洲 07–13", 7, 13), ("美國 13–21", 13, 21), ("收市 21–23", 21, 23)):
        hh = x.index.hour; m = ((hh >= h0) | (hh < h1)) if h0 > h1 else ((hh >= h0) & (hh < h1)); s = st(x[m])
        L.append(f"| {nm} | {s['n']:,} | {1e4 * s['mean']:+.2f}bp | {1e4 * g[m].mean():+.2f}bp | {s['t']:+.2f} |")
    L += ["", "- 註：第一次跑 pandas 3 嘅 stack() 唔會自動剔走空格，次數同 t 計錯（方向同結論唔變）；已修正後重出，數字以本版為準。"]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
