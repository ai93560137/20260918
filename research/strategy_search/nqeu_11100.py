"""[IDEAS #11100] NAS100 前 2 小時通道只做多、只喺歐洲時段（美東 03:00–08:59）開倉——2016-01–2022-07 獨立驗證。
規格同門檻以 IDEAS 預先登記為準（11-18 02:37 UTC），只測一次。
數據：GCS xau/sig/duka_h1_<sym>/<YYYY-MM>.json（Dukascopy 1 小時 [utc, o, h, l, c]，只讀）；每月檔價格除數唔同，按上月尾比例校正（只差 10 嘅次方）。
用法：python3 research/strategy_search/nqeu_11100.py → NQEU_11100.md"""
import datetime as dt
import math
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "gb_rulesim"))
import gb_rulesim as gb   # noqa: E402

OUT = os.path.join(HERE, "NQEU_11100.md")
SPREAD, SWAP = 0.000115, 0.0003
P0, P1, MID = "2016-01-01", "2022-08-01", "2019-04-01"
L3, L12, END = "2023-11-01", "2025-11-01", "2026-11-01"


def h1(sym):
    g = gb.Gcs(); rows, last = [], None
    for nm in sorted(g.list(f"xau/sig/duka_h1_{sym}/")):
        r = [x for x in (g.read_json(nm) or []) if not (x[1] == x[2] == x[3] == x[4])]
        if not r:
            continue
        k = 1.0 if last is None else 10 ** round(math.log10(r[0][1] / last))
        rows += [(int(x[0]), x[1] / k, x[2] / k, x[3] / k, x[4] / k) for x in r]; last = r[-1][4] / k
    d = pd.DataFrame(rows, columns=["t", "o", "h", "l", "c"]).drop_duplicates("t").sort_values("t").reset_index(drop=True)
    return d


def swap_nights(a, b):
    A = pd.Timestamp(a, unit="s", tz="UTC").tz_convert("America/New_York"); B = pd.Timestamp(b, unit="s", tz="UTC").tz_convert("America/New_York")
    n = 0.0; d = (A - pd.Timedelta(hours=17)).normalize() + pd.Timedelta(hours=17)
    if d <= A:
        d += pd.Timedelta(days=1)
    while d <= B:
        if d.dayofweek < 5:
            n += 3.0 if d.dayofweek == 4 else 1.0
        d += pd.Timedelta(days=1)
    return n


def sim(d):
    up = d.h.rolling(2).max().shift(1).values; dn = d.l.rolling(2).min().shift(1).values
    et = pd.to_datetime(d.t, unit="s", utc=True).dt.tz_convert("America/New_York"); hr = et.dt.hour.values; wd = et.dt.dayofweek.values
    o, h, l, t = d.o.values, d.h.values, d.l.values, d.t.values; pos, tr = 0, []
    for i in range(len(d)):
        if up[i] != up[i]:
            continue
        if pos:
            if l[i] <= dn[i]:
                px = min(o[i], dn[i]); r = px / e - 1 - SPREAD - SWAP * swap_nights(t0, t[i]); tr.append((t0, r)); pos = 0
            continue
        if wd[i] < 5 and 3 <= hr[i] <= 8 and h[i] >= up[i]:
            e = max(o[i], up[i]); t0 = t[i]
            if l[i] <= dn[i]:   # 入場嗰支 K 都穿下軌：當即刻止蝕（保守）
                tr.append((t0, dn[i] / e - 1 - SPREAD)); continue
            pos = 1
    s = pd.Series([x[1] for x in tr], index=pd.to_datetime([x[0] for x in tr], unit="s"))
    return s[s.index < END]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    X = sim(h1("usatechidxusd")); M = X[(X.index >= P0) & (X.index < P1)]; A, B = M[M.index < MID], M[M.index >= MID]; l3, l12 = X[X.index >= L3], X[X.index >= L12]
    G = sim(h1("deuidxeur")); S = sim(h1("usa500idxusd")); Gm = G[(G.index >= P0) & (G.index < P1)]; Sm = S[(S.index >= P0) & (S.index < P1)]
    c1 = M.mean() > 0 and ts(M) >= 2.5; c2 = np.sign(A.mean()) == np.sign(B.mean()) and B.mean() >= 0.5 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = Gm.mean() > 0 or Sm.mean() > 0
    ok = c1 and c2 and c3 and c4
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    out = ["# #11100：NAS100 前 2 小時通道只做多、只喺歐洲時段開倉（獨立驗證）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 1 小時；開倉美東 03:00–08:59；每筆扣 spread 0.0115%＋swap 0.03%／晚（三倍日星期五）；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**主判 2016-01–2022-07**", M), ("前半（2016-01–2019-03）", A), ("後半（2019-04–2022-07）", B), ("全期（數據起–2026-10）", X),
                   ("最近 3 年", l3), ("最近 12 個月", l12), ("GER40 主判期", Gm), ("US500 主判期", Sm)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean()) if len(x) else '—'} | {ts(x):+.2f} | {100 * (x > 0).mean() if len(x) else 0:.0f}% | {pc(x.sum())} |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 跨市場：{'✓' if c4 else '✗'}",
            "- 按年：" + "、".join(f"{y} {pc(g.sum())}（{len(g)}）" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
