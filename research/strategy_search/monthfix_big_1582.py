"""[IDEAS #1582–#1583] 假設 H22：月尾定盤前對沖盤，只做相對回報差距 ≥ 2.88% 嘅月份；用未睇過嘅貨幣同交叉盤驗證。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/monthfix_big_1582.py → MONTHFIX_BIG_1582.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402
import monthfix_1579 as M  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "MONTHFIX_BIG_1582.md")
TAU = 0.0288
# 品種: (「外國」指數, 基準指數, 外幣回報方向, 每個來回成本)
NEWC = {"USDSEK": ("^OMX", "^GSPC", -1, 0.00020), "USDNOK": ("OSEBX.OL", "^GSPC", -1, 0.00020), "USDMXN": ("^MXX", "^GSPC", -1, 0.00040), "USDSGD": ("^STI", "^GSPC", -1, 0.00020),
        "USDZAR": ("^JN0U.JO", "^GSPC", -1, 0.00040), "USDILS": ("^TA125.TA", "^GSPC", -1, 0.00040)}
CROSS = {"EURGBP": ("^GDAXI", "^FTSE", 1, 0.00012), "EURJPY": ("^GDAXI", "^N225", 1, 0.00012)}
SEEN = {s: (ix, "^GSPC", sg, c) for s, (ix, sg, c) in M.PAIRS.items()}
ts = M.ts


def run(spec):
    R, C = {}, {}
    for s, (ix, bx, sg, cost) in spec.items():
        try:
            w = sg * FX.window(s, M.MAIN)
        except Exception as exc:  # noqa: BLE001
            print("冇數據：", s, str(exc)[:80]); continue
        if len(w) < 500:
            print("數據唔夠：", s, len(w)); continue
        px, bp_ = PM.series(ix), PM.series(bx); r = {}
        for m, d in M.pick(w, 1).items():
            z = M.mtd(px, d) - M.mtd(bp_, d)
            if not np.isnan(z) and abs(z) >= TAU:
                r[m] = -np.sign(z) * w[d]
        R[s] = pd.Series(r, dtype=float); C[s] = cost
    return pd.DataFrame(R), C


def main():
    bp = lambda x: f"{1e4 * x:+.2f} 點子"  # noqa: E731
    RN, CN = run(NEWC); RC, CC = run(CROSS); RS, CS = run(SEEN); RV = pd.concat([RN, RC], axis=1); P = RV.mean(axis=1).dropna().sort_index(); P15 = P[P.index >= "2015-01"]
    enough = [c for c in RV if RV[c].count() >= 20]; npos = sum(RV[c].mean() > 0 for c in enough)
    ok = len(enough) >= 4 and P.mean() > 0 and ts(P) >= 2 and P15.mean() > 0 and npos >= 0.6 * len(enough)
    v = "判唔到（有 ≥ 20 次交易嘅品種少過 4 個）" if len(enough) < 4 else ("✅ 支持" if ok else ("❌ 證偽" if P.mean() <= 0 else "未能判斷"))
    out = ["# #1582–#1583：假設 H22 月尾定盤前對沖盤——只做相對回報差距 ≥ 2.88% 嘅月份", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價（倫敦 12–16 點）；Yahoo 指數日線；1 點子＝0.01%；只讀研究", "",
           "## #1582 驗證（未睇過嘅品種）", "", "| 品種（指數） | 起始 | 交易次數 | 每次回報（t） | 2015 之後 | 勝率 |", "|---|---|---|---|---|---|"]
    for c in RV:
        x = RV[c].dropna().sort_index(); sp = {**NEWC, **CROSS}[c]
        out.append(f"| {c}（{sp[0]} 對 {sp[1]}） | {x.index[0]} | {len(x)} | {bp(x.mean())}（t {ts(x):+.2f}） | {bp(x[x.index >= '2015-01'].mean())} | {100 * (x > 0).mean():.0f}% |")

    def tot(lab, X):
        p = X.mean(axis=1).dropna().sort_index()
        if len(p) > 20:
            out.append(f"| {lab} | {p.index[0]} | {len(p)} 個月 | {bp(p.mean())}（t {ts(p):+.2f}） | {bp(p[p.index >= '2015-01'].mean())}（t {ts(p[p.index >= '2015-01']):+.2f}） | {100 * (p > 0).mean():.0f}% |")
    tot("**全部驗證品種等權**", RV); tot("只計新貨幣", RN); tot("只計交叉盤", RC); tot("已睇七個貨幣對（對照，#1581 已知）", RS)
    out += ["", f"- 有 ≥ 20 次交易嘅品種 {len(enough)} 個，其中為正 {npos} 個；判決：**{v}**", ""]
    RA = pd.concat([RS, RV], axis=1); CA = {**CS, **CN, **CC}; NA = pd.DataFrame({c: RA[c] - CA[c] for c in RA}); Q = NA.mean(axis=1).dropna().sort_index(); G = RA.mean(axis=1).dropna().sort_index(); Q5 = Q[Q.index >= "2021-11"]
    ok83 = v.startswith("✅") and Q.mean() > 0 and ts(Q) >= 2 and Q5.mean() > 0; yrs = (Q.index[-1] - Q.index[0]).n / 12
    out += ["## #1583 扣成本（已睇七個＋驗證品種合併）", "", "| | 有訊號月數 | 每月平均（t） | 年化 Sharpe（按有訊號月份） | 最近 5 年（t） |", "|---|---|---|---|---|",
            f"| 未扣成本 | {len(G)} | {bp(G.mean())}（t {ts(G):+.2f}） | {G.mean() / G.std() * np.sqrt(len(G) / yrs):.2f} | {bp(G[G.index >= '2021-11'].mean())}（t {ts(G[G.index >= '2021-11']):+.2f}） |",
            f"| 扣成本 | {len(Q)} | {bp(Q.mean())}（t {ts(Q):+.2f}） | {Q.mean() / Q.std() * np.sqrt(len(Q) / yrs):.2f} | {bp(Q5.mean())}（t {ts(Q5):+.2f}） |", "",
            f"- 每年交易次數（全部品種合計）：{RA.count().sum() / yrs:.0f}；判決：**{'✅ 合格' if ok83 else '❌ 唔合格'}**",
            "- 逐年（合併，扣成本，點子／有訊號月）：" + "、".join(f"{y} {1e4 * x.mean():+.1f}" for y, x in Q.groupby(Q.index.year)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
