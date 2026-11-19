"""#1531–#1533 事後穩健性檢查（冇預先登記）：做多成交改為「按市值逐月入賬」（唔係出場月一次過入賬），再同買入持有比。
原因：出場月入賬會令策略同買入持有時間錯配，壓低 beta、推高 alpha，亦令跨市場相關性假低、組合 Sharpe 假高。
用法：python3 research/strategy_search/longonly_mtm.py（輸出附加落 LONGONLY_1531.md）"""
import multiprocessing as mp
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fund_1464 as F        # noqa: E402
import general_1527 as G     # noqa: E402
import longonly_1531 as LO   # noqa: E402
import persist_1523 as PS    # noqa: E402

CACHE = "/tmp/longonly_mtm.pkl"


def work(arg):
    cat, name, tk, cf = arg
    days = G.ohlc(tk); P, fl = F.precompute(days, [r for _, r in F.GOLD], 0.0); tr, _ = F.sim_daily(days, P, fl, list(F.GOLD), 1.0, 0.0)
    cl = pd.Series([r["c"] for _, r in days], index=[k for k, _ in days]); op = {k: r["o"] for k, r in days}; me = cl.groupby(pd.to_datetime(cl.index * 86400, unit="s").to_period("M")).last(); s = pd.Series(0.0, index=LO.IDX)
    for b, t0, t1, sg, pnl, risk in tr:
        d0 = t0 // 86400
        if sg != 1 or risk <= 0 or d0 not in op or not (pd.Timestamp(G.T0) <= pd.Timestamp(t0, unit="s") <= pd.Timestamp(G.T1)):
            continue
        e = op[d0]; m0 = pd.Timestamp(t0, unit="s").to_period("M"); m1 = pd.Timestamp(t1, unit="s").to_period("M"); prev = 0.0
        for m in pd.period_range(m0, m1, freq="M"):
            v = (pnl - cf * e) / risk if m == m1 else ((me[m] - e) / risk if m in me.index else prev)
            if m in s.index:
                s[m] += v - prev
            prev = v
    return name, s


def main():
    mk = [m for m in G.MK if m[1] != "黃金"]
    if os.path.exists(CACHE):
        res = pickle.load(open(CACHE, "rb"))
    else:
        with mp.Pool(4) as pool:
            res = dict(pool.map(work, mk, chunksize=1))
        pickle.dump(res, open(CACHE, "wb"))
    ng = [m[1] for m in mk]; cls = {n: c for c, n, _, _ in G.MK}; tks = {n: t for _, n, t, _ in G.MK}; B = pd.DataFrame({n: LO.bh(tks[n]) for n in ng}); M = pd.DataFrame(res)[ng].where(B.notna()); h = len(LO.IDX) // 2
    L = ["", "## 事後穩健性檢查：按市值逐月入賬（冇預先登記）", "", "預先登記嘅做法係成筆損益喺出場月入賬。咁會同買入持有時間錯配：beta 被壓低、alpha 被推高，跨市場相關性亦假低。下表改為每個月尾按市價計未平倉損益，其他一樣。", "",
         "| 組合 | 市場數 | 每月 | alpha（t） | beta | 前半／後半 alpha t | 只做多 Sharpe | 前半／後半 | 2021–26 | 買入持有 Sharpe |", "|---|---|---|---|---|---|---|---|---|---|"]
    def line(lab, cols):
        p, b = M[cols].mean(axis=1), B[cols].mean(axis=1); a, t, be = LO.ols(p, b); _, t1, _ = LO.ols(p.iloc[:h], b.iloc[:h]); _, t2, _ = LO.ols(p.iloc[h:], b.iloc[h:]); r = p[p.index.year >= 2021]
        return f"| {lab} | {len(cols)} | {p.mean():+.3f}R | {a:+.3f}R（t {t:+.2f}） | {be:.2f} | {t1:+.2f}／{t2:+.2f} | {G.sh(p):.2f} | {G.sh(p.iloc[:h]):.2f}／{G.sh(p.iloc[h:]):.2f} | {G.sh(r):.2f} | {G.sh(b.dropna()):.2f} |"
    L += [line("38 個非黃金市場", ng), line("剔走比特幣", [n for n in ng if n != "比特幣"]), line("券商有嘅", [n for n in ng if n in G.BROKER])]
    for c in ("貴金屬", "股指", "債", "能源＋商品", "外匯"):
        L.append(line(c, [k for k in ng if PS.CLS5.get(cls[k], cls[k]) == c]))
    na = nsh = 0
    for n in ng:
        a, t, _ = LO.ols(M[n], B[n]); na += a > 0; nsh += G.sh(M[n].dropna()) > G.sh(B[n].dropna())
    L += ["", f"- 逐個市場：alpha 為正 {na}／{len(ng)}；只做多 Sharpe 高過買入持有 {nsh}／{len(ng)}", ""]
    print("\n".join(L)); return L


if __name__ == "__main__":
    main()
