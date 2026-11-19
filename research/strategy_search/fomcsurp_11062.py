"""[IDEAS #11062] 假設 R63：議息「驚喜」（議息日 2 年期孳息變動）之後 5 日金價延續。規格同門檻以 IDEAS 預先登記為準（11-17 12:49 UTC），只測一次。
用法：python3 research/strategy_search/fomcsurp_11062.py → FOMCSURP_11062.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd_1558 as CW   # noqa: E402
import hkctrl_1661 as HC  # noqa: E402

OUT = os.path.join(HERE, "FOMCSURP_11062.md")
MD = os.path.join(HERE, "..", "macro_data")
START, END, TC, SPLIT, THR = "1994-02-01", "2026-10-31", 0.0005, "2010-01-01", 0.03


def fred(s):
    y = pd.read_csv(os.path.join(MD, f"fred_{s}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); y.index = pd.to_datetime(y.index); return y


def events(px):
    d = pd.concat([pd.read_csv(os.path.join(MD, f), parse_dates=["date"]).date for f in ("fomc_dates_1994.csv", "fomc_dates.csv")]).drop_duplicates().sort_values()
    d = d[(d >= START) & (d <= END)]; y2 = fred("DGS2"); px = px.dropna(); rows = []
    for D in d:
        if D not in y2.index:
            continue
        k = y2.index.get_loc(D)
        if k < 1:
            continue
        dlt = y2.iloc[k] - y2.iloc[k - 1]; i = px.index.searchsorted(D, side="right")   # D+1
        if i + 5 >= len(px):
            continue
        rows.append((D, float(dlt), px.iloc[i + 5] / px.iloc[i] - 1))
    return pd.DataFrame(rows, columns=["d", "dy", "r"]).set_index("d")


def slope(E):
    X = np.column_stack([np.ones(len(E)), E.dy.values]); b = np.linalg.lstsq(X, E.r.values, rcond=None)[0]; e = E.r.values - X @ b
    se = np.sqrt(e.var(ddof=2) / ((E.dy - E.dy.mean()) ** 2).sum()); return float(b[1]), float(b[1] / se)


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    G = events(CW.price("stooq:xauusd")); b, t = slope(G); A, B = G[G.index < SPLIT], G[G.index >= SPLIT]; ba, ta = slope(A); bb, tb = slope(B)
    sig = np.where(G.dy >= THR, -1, np.where(G.dy <= -THR, 1, 0)); T = pd.Series(sig * G.r.values - TC, index=G.index)[sig != 0]
    tt = float(T.mean() / T.std(ddof=1) * np.sqrt(len(T))); l3 = T[T.index >= "2023-11-01"]
    E = events(fred("DEXUSEU")); be, te = slope(E)
    c1 = b < 0 and t <= -2.5; c2 = T.mean() > 0 and tt >= 2.0; c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = l3.sum() > 0; c5 = be < 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11062：假設 R63 議息驚喜之後 5 日金價延續", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；議息 {len(G)} 次（{G.index[0]:%Y-%m}–{G.index[-1]:%Y-%m}）；Δ＝議息日 DGS2 變動；金價 D+1 收市 → D+6 收市；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（Δ 每 1 個百分點） | t |", "|---|---|---|",
           f"| **黃金全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2009） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2010 起） | {pc(bb)} | {tb:+.2f} |", f"| EURUSD（跨資產） | {pc(be)} | {te:+.2f} |", "",
           f"- 交易關（|Δ| ≥ 3 點子先做，扣 0.05%）：{len(T)} 次，每次淨 {pc(T.mean())}（t {tt:+.2f}）；最近 3 年 {pc(l3.sum())}（{len(l3)} 次）",
           f"- (1) 斜率 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) 交易關：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) EURUSD：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
