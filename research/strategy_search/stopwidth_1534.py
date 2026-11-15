"""[IDEAS #1534–#1536] 假設 H8：闊止蝕係普遍優勢。同一套入場同出場，只改止蝕距離（真倉距離 × m），按市值逐月入賬。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/stopwidth_1534.py → STOPWIDTH_1534.md"""
import datetime as dt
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
import persist_1523 as PS    # noqa: E402

OUT = os.path.join(HERE, "STOPWIDTH_1534.md")
CACHE = "/tmp/stopwidth_1534.pkl"
IDX = pd.period_range("2006-01", "2026-10", freq="M")
MS = (("窄 m 1/3", 1 / 3), ("闊 m 1（真倉）", 1.0), ("更闊 m 5/3", 5 / 3), ("唔設止蝕", 100.0))
RULES = [r for _, r in F.GOLD]


def work(arg):
    cat, name, tk, cf = arg
    days = G.ohlc(tk); P, fl = F.precompute(days, RULES, 0.0)
    cl = pd.Series([r["c"] for _, r in days], index=[k for k, _ in days]); op = {k: r["o"] for k, r in days}; me = cl.groupby(pd.to_datetime(cl.index * 86400, unit="s").to_period("M")).last(); out = {}
    for lab, m in MS:
        Pm = {r: {"sig": [({**s, "risk": s["risk"] * m} if s else None) for s in P[r]["sig"]], "xl": P[r]["xl"], "xs": P[r]["xs"]} for r in RULES}
        tr, _ = F.sim_daily(days, Pm, fl, list(F.GOLD), 1.0, 0.0); S = {r: pd.Series(0.0, index=IDX) for r in RULES}; rule = dict(F.GOLD)
        for b, t0, t1, sg, pnl, risk in tr:
            d0 = t0 // 86400
            if risk <= 0 or d0 not in op or not (pd.Timestamp(G.T0) <= pd.Timestamp(t0, unit="s") <= pd.Timestamp(G.T1)):
                continue
            e = op[d0]; base = risk / m; s = S[rule[b]]; m1 = pd.Timestamp(t1, unit="s").to_period("M"); prev = 0.0
            for mm in pd.period_range(pd.Timestamp(t0, unit="s").to_period("M"), m1, freq="M"):
                v = (pnl - cf * e) / base if mm == m1 else (sg * (me[mm] - e) / base if mm in me.index else prev)
                if mm in s.index:
                    s[mm] += v - prev
                prev = v
        out[lab] = pd.DataFrame(S)
    return name, out


def mdd(x):
    c = x.cumsum(); return float((c.cummax() - c).max())


def main():
    if os.path.exists(CACHE):
        res = pickle.load(open(CACHE, "rb"))
    else:
        with mp.Pool(4) as pool:
            res = dict(pool.map(work, G.MK, chunksize=1))
        pickle.dump(res, open(CACHE, "wb"))
    cls = {n: c for c, n, _, _ in G.MK}; ng = [n for n in res if n != "黃金"]; sh = G.sh; h = len(IDX) // 2; N, W = MS[0][0], MS[1][0]
    M = {lab: pd.DataFrame({n: res[n][lab].sum(axis=1) for n in res}) for lab, _ in MS}     # 每市場（5 條規則合計）
    pool = lambda lab, cols: M[lab][cols].mean(axis=1)  # noqa: E731
    L = ["# #1534–#1536：假設 H8 闊止蝕係普遍優勢（38 個非黃金市場，2006–2026）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；5 條日線規則、多空都做；只改止蝕距離（真倉距離 × m）；損益單位＝÷ 真倉止蝕距離；按市值逐月入賬；只讀研究", "",
         "## 等權組合（38 個非黃金市場）", "", "| 版本 | 每月平均 | Sharpe | 前半／後半 | 2021–26 | 最大回撤（R） |", "|---|---|---|---|---|---|"]
    S = {}
    for lab, _ in MS:
        p = pool(lab, ng); S[lab] = (sh(p), sh(p.iloc[:h]), sh(p.iloc[h:]), sh(p[p.index.year >= 2021])); L.append(f"| {lab} | {p.mean():+.3f}R | {S[lab][0]:.2f} | {S[lab][1]:.2f}／{S[lab][2]:.2f} | {S[lab][3]:.2f} | {mdd(p):.1f} |")
    nw = sum(1 for n in ng if sh(M[W][n]) > sh(M[N][n])); n38 = len(ng)
    ok = nw >= 25 and S[W][1] > S[N][1] and S[W][2] > S[N][2]; v34 = "✅ 支持" if ok else ("❌ 證偽" if (nw <= 19 or S[W][0] <= S[N][0]) else "未能判斷")
    L += ["", "## #1534 主測試", "", f"- 闊嘅 Sharpe 高過窄嘅市場 {nw}／{n38}；等權組合闊對窄：全期 {S[W][0]:.2f} 對 {S[N][0]:.2f}，前半 {S[W][1]:.2f} 對 {S[N][1]:.2f}，後半 {S[W][2]:.2f} 對 {S[N][2]:.2f}", f"- 黃金自己：闊 {sh(M[W]['黃金']):.2f} 對 窄 {sh(M[N]['黃金']):.2f}", f"- 判決：**{v34}**", "",
          "## #1535 一般有效性", "", "| 分組 | 市場數 | 窄 Sharpe | 闊 Sharpe | 闊較高？ |", "|---|---|---|---|---|"]; ca = 0
    for c in ("貴金屬", "股指", "債", "能源＋商品", "外匯"):
        cols = [k for k in ng if PS.CLS5.get(cls[k], cls[k]) == c]; a, b = sh(pool(N, cols)), sh(pool(W, cols)); ca += b > a; L.append(f"| {c} | {len(cols)} | {a:.2f} | {b:.2f} | {'✓' if b > a else '✗'} |")
    cb = 0
    for r in RULES:
        a = sh(pd.DataFrame({n: res[n][N][r] for n in ng}).mean(axis=1)); b = sh(pd.DataFrame({n: res[n][W][r] for n in ng}).mean(axis=1)); cb += b > a; L.append(f"| 規則 {r} | {n38} | {a:.2f} | {b:.2f} | {'✓' if b > a else '✗'} |")
    cc = S[W][3] > S[N][3]; ok35 = ca >= 4 and cb >= 4 and cc
    L += ["", f"- (a) 類別 {ca}／5；(b) 規則 {cb}／5；(c) 2021–26 闊 {S[W][3]:.2f} 對 窄 {S[N][3]:.2f} → {'✓' if cc else '✗'} → **{'✅ 過' if ok35 else '❌ 未過'}**", ""]
    dose = S[N][0] < S[W][0] and S[MS[2][0]][0] >= S[N][0]; ok36 = S[W][0] >= 0.5 and S[W][1] > 0.3 and S[W][2] > 0.3 and S[W][3] > 0.5
    bk = [n for n in ng if n in G.BROKER]
    L += ["## #1536 劑量同賺唔賺錢", "", f"- 劑量：Sharpe 窄 {S[N][0]:.2f} → 闊 {S[W][0]:.2f} → 更闊 {S[MS[2][0]][0]:.2f} → 唔設止蝕 {S[MS[3][0]][0]:.2f} → **{'有劑量關係' if dose else '冇劑量關係'}**", f"- 賺錢（闊）：Sharpe {S[W][0]:.2f}、前後半 {S[W][1]:.2f}／{S[W][2]:.2f}、2021–26 {S[W][3]:.2f} → **{'✅ 合格' if ok36 else '❌ 唔合格'}**",
          "- 券商有嘅 " + str(len(bk)) + " 個（描述性）：" + "；".join(f"{lab} {sh(pool(lab, bk)):.2f}" for lab, _ in MS), "", "## 逐個市場 Sharpe", "", "| 市場 | 類別 | " + " | ".join(lab for lab, _ in MS) + " |", "|---|---|---|---|---|---|"]
    for n in sorted(res, key=lambda k: -(sh(M[W][k]) - sh(M[N][k]))):
        L.append(f"| {n} | {cls[n]} | " + " | ".join(f"{sh(M[lab][n]):.2f}" for lab, _ in MS) + " |")
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
