"""[IDEAS #11002] 假設 R3：港股盤中 15 分鐘急動 → 之後 15 分鐘 AUDUSD／XAUUSD 跟唔跟。
規格同門檻以 IDEAS 預先登記為準（11-16 UTC），只測一次。
用法：HK_K1M_DIR=<快取> python3 research/strategy_search/hkleadfx_11002.py → HKLEADFX_11002.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import fixmin_1700 as FM      # noqa: E402  M1 載入（xau/sig/cache/mt5x，只讀）
import hkexpiry_11000 as HX   # noqa: E402  富途 1 分鐘 K 載入

OUT = os.path.join(HERE, "HKLEADFX_11002.md")
SYM = {"AUDUSD": 0.00012, "XAUUSD": 0.00015}
START, END = "2022-08-08", "2026-10-30"
SPLIT = "2024-09-01"
SLOTS = [f"{h:02d}:{m:02d}" for h, m in [(10, 0), (10, 15), (10, 30), (10, 45), (11, 0), (11, 15),
                                         (13, 15), (13, 30), (13, 45), (14, 0), (14, 15), (14, 30), (14, 45), (15, 0)]]


def hk_prices():
    import pandas as pd  # noqa: F811
    parts = []
    for y in range(2022, 2027):
        fn = os.path.join(HX.CACHE, f"HSI_{y}.csv")
        if not os.path.exists(fn):
            HX.load("HSI")
        parts.append(pd.read_csv(fn, usecols=["time_hkt", "close"], parse_dates=["time_hkt"]))
    d = pd.concat(parts); d = d[d.close > 0]
    d = d[(d.time_hkt >= START) & (d.time_hkt <= END + " 23:59")]
    return d.set_index("time_hkt").close


def ols_t(y, x):
    X = np.column_stack([np.ones(len(x)), x]); b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b; s2 = e @ e / (len(y) - 2); V = s2 * np.linalg.inv(X.T @ X)
    return float(b[1]), float(b[1] / np.sqrt(V[1, 1]))


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    P = hk_prices()
    rows = []
    for d in sorted(set(P.index.normalize())):
        for s in SLOTS:
            t0 = d + pd.Timedelta(hours=int(s[:2]), minutes=int(s[3:]))
            t1, t2 = t0 + pd.Timedelta(minutes=15), t0 + pd.Timedelta(minutes=30)
            if t0 in P.index and t1 in P.index:
                rows.append((d, s, t0, t1, t2, P[t1] / P[t0] - 1))
    G = pd.DataFrame(rows, columns=["d", "slot", "t0", "t1", "t2", "x"])
    # 滾動門檻：同時段之前 250 個交易日 |x| 嘅第 90 百分位（shift 1，唔偷看）
    G = G.sort_values(["slot", "d"])
    G["thr"] = G.groupby("slot").x.transform(lambda v: v.abs().rolling(250, min_periods=250).quantile(0.9).shift(1))
    G = G.sort_values("t0").reset_index(drop=True)
    utc = lambda ts: ((ts - pd.Timedelta(hours=8)) - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)  # noqa: E731
    out = ["# #11002：假設 R3 港股盤中 15 分鐘急動 → 之後 15 分鐘澳元／黃金", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；恒指 1 分鐘 K（富途）＋券商 M1（AUDUSD、XAUUSD）；{START}–{END}；港股 {len(SLOTS)} 個 15 分鐘格／日；只讀研究，只測一次", "",
           "## 統計關：y（之後 15 分鐘）對 x（恒指 15 分鐘）迴歸", "",
           "| 資產 | 格數 | 斜率 | t | 前半斜率（t） | 後半斜率（t） | 最近 12 個月斜率 | 統計關 |", "|---|---|---|---|---|---|---|---|"]
    trade_out, verdicts = [], {}
    for sym, cost in SYM.items():
        t, c = FM.load(sym)
        p1, p2 = FM.px_at(t, c, utc(G.t1).values), FM.px_at(t, c, utc(G.t2).values)
        y = pd.Series(p2 / p1 - 1, index=G.index)
        m = y.notna() & (y.abs() < 0.02)
        D = G[m].assign(y=y[m])
        b, tt = ols_t(D.y.values, D.x.values)
        A, B, L = D[D.d < SPLIT], D[D.d >= SPLIT], D[D.d >= "2025-11-01"]
        bA, tA = ols_t(A.y.values, A.x.values); bB, tB = ols_t(B.y.values, B.x.values); bL, _ = ols_t(L.y.values, L.x.values)
        stat = abs(tt) >= 3.0 and np.sign(bA) == np.sign(bB) == np.sign(bL)
        out.append(f"| {sym} | {len(D)} | {b:+.4f} | {tt:+.2f} | {bA:+.4f}（{tA:+.2f}） | {bB:+.4f}（{tB:+.2f}） | {bL:+.4f} | {'✓' if stat else '✗'} |")
        sg = np.sign(b) if b != 0 else 1.0
        T = D[D.thr.notna() & (D.x.abs() > D.thr)]
        net = pd.Series((sg * np.sign(T.x) * T.y - cost).values, index=T.d.values)
        l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
        trade = len(net) > 30 and net.mean() > 0 and FM.ts(net) >= 2.0 and l3.sum() > 0 and l12.sum() > 0
        verdicts[sym] = stat and trade
        trade_out.append(f"| {sym} | {'跟' if sg > 0 else '逆'} | {len(net)} | {bp(net.mean())} | {FM.ts(net):+.2f} | {100 * (net > 0).mean():.0f}% | {bp(l3.sum())}（{len(l3)}） | {bp(l12.sum())}（{len(l12)}） | 未扣成本 {bp((net + cost).mean())} | {'✓' if trade else '✗'} |")
    out += ["", "## 交易關：|x| > 滾動第 90 百分位先做，持 15 分鐘（單位：點子＝0.01%）", "",
            "| 資產 | 方向 | 筆數 | 每筆淨 | t | 為正 | 最近 3 年合計 | 最近 12 個月合計 | 備註 | 交易關 |", "|---|---|---|---|---|---|---|---|---|---|"] + trade_out
    ok = any(verdicts.values())
    out += ["", f"## 判決：**{'✅ 合格：' + '、'.join(k for k, v in verdicts.items() if v) if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
