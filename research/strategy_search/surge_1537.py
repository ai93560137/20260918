"""[IDEAS #1537–#1539] 假設 H9：急升後跟入好過回調入場。四個版本方向／止蝕／出場一樣，只係入場觸發唔同；按市值逐月入賬。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/surge_1537.py → SURGE_1537.md"""
import datetime as dt
import multiprocessing as mp
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", ".."))
import fund_1464 as F        # noqa: E402
import general_1527 as G     # noqa: E402
import persist_1523 as PS    # noqa: E402
from xau import trend_d1rules as D1R  # noqa: E402

OUT = os.path.join(HERE, "SURGE_1537.md")
CACHE = "/tmp/surge_1537.pkl"
IDX = pd.period_range("2006-01", "2026-10", freq="M")
VS = (("急動 A", "tdsurge"), ("回調 A", "tdx50"), ("急動 B", "surgeB"), ("回調 B", "pullB"))
F.D1R.MAX_BARS["surgeB"] = 250; F.D1R.MAX_BARS["pullB"] = 250


def custom(days):
    c = np.array([r["c"] for _, r in days]); n = len(c); a = D1R.atr(days); cs = np.concatenate([[0.0], np.cumsum(c)])
    sma = lambda k, j: (cs[j + 1] - cs[j + 1 - k]) / k  # noqa: E731
    sb = [None] * n; pb = [None] * n
    for j in range(202, n):
        if a[j] is None or a[j - 1] is None:
            continue
        m200 = sma(200, j); d = 1 if c[j] > m200 else (-1 if c[j] < m200 else 0)
        if not d:
            continue
        if d * (c[j] - c[j - 1]) >= 2.0 * a[j - 1]:
            sb[j] = {"side": d, "risk": 3 * a[j]}
        m1, m0 = sma(20, j), sma(20, j - 1)
        if (c[j] > m1 and c[j - 1] <= m0) if d > 0 else (c[j] < m1 and c[j - 1] >= m0):
            pb[j] = {"side": d, "risk": 3 * a[j]}
    return sb, pb


def work(arg):
    cat, name, tk, cf = arg
    days = G.ohlc(tk); P, fl = F.precompute(days, ["tdsurge", "tdx50"], 0.0); sb, pb = custom(days)
    P["surgeB"] = {"sig": sb, "xl": P["tdsurge"]["xl"], "xs": P["tdsurge"]["xs"]}; P["pullB"] = {"sig": pb, "xl": P["tdsurge"]["xl"], "xs": P["tdsurge"]["xs"]}
    tr, _ = F.sim_daily(days, P, fl, list(VS), 1.0, 0.0)
    cl = pd.Series([r["c"] for _, r in days], index=[k for k, _ in days]); op = {k: r["o"] for k, r in days}; me = cl.groupby(pd.to_datetime(cl.index * 86400, unit="s").to_period("M")).last()
    out = {v: {"L": pd.Series(0.0, index=IDX), "S": pd.Series(0.0, index=IDX), "n": 0, "R": 0.0, "days": 0.0} for v, _ in VS}
    for b, t0, t1, sg, pnl, risk in tr:
        d0 = t0 // 86400
        if risk <= 0 or d0 not in op or not (pd.Timestamp(G.T0) <= pd.Timestamp(t0, unit="s") <= pd.Timestamp(G.T1)):
            continue
        e = op[d0]; o = out[b]; s = o["L" if sg > 0 else "S"]; m1 = pd.Timestamp(t1, unit="s").to_period("M"); prev = 0.0; fin = (pnl - cf * e) / risk; o["n"] += 1; o["R"] += fin; o["days"] += (t1 - t0) / 86400
        for mm in pd.period_range(pd.Timestamp(t0, unit="s").to_period("M"), m1, freq="M"):
            v = fin if mm == m1 else (sg * (me[mm] - e) / risk if mm in me.index else prev)
            if mm in s.index:
                s[mm] += v - prev
            prev = v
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
    cls = {n: c for c, n, _, _ in G.MK}; ng = [n for n in res if n != "黃金"]; sh = G.sh; h = len(IDX) // 2
    M = {v: pd.DataFrame({n: res[n][v]["L"] + res[n][v]["S"] for n in res}) for v, _ in VS}; ML = {v: pd.DataFrame({n: res[n][v]["L"] for n in res}) for v, _ in VS}; MS_ = {v: pd.DataFrame({n: res[n][v]["S"] for n in res}) for v, _ in VS}
    L = ["# #1537–#1539：假設 H9 急升後跟入對回調入場（38 個非黃金市場，2006–2026）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；四個版本方向（SMA200）、止蝕（3×ATR）、出場（10 日相反極端／穿返 SMA200）一樣，只係入場唔同；多空都做；R＝損益 ÷ 止蝕距離（已扣成本）；按市值逐月入賬；只讀研究", "",
         "## 等權組合（38 個非黃金市場）", "", "| 版本 | 張數 | 每張平均 R | 平均持倉日數 | 每月平均 | Sharpe | 前半／後半 | 2021–26 | 最大回撤（R） |", "|---|---|---|---|---|---|---|---|---|"]
    S = {}
    for v, _ in VS:
        p = M[v][ng].mean(axis=1); nt = sum(res[n][v]["n"] for n in ng); S[v] = (sh(p), sh(p.iloc[:h]), sh(p.iloc[h:]), sh(p[p.index.year >= 2021]))
        L.append(f"| {v} | {nt} | {sum(res[n][v]['R'] for n in ng) / nt:+.3f} | {sum(res[n][v]['days'] for n in ng) / nt:.0f} | {p.mean():+.3f}R | {S[v][0]:.2f} | {S[v][1]:.2f}／{S[v][2]:.2f} | {S[v][3]:.2f} | {mdd(p):.1f} |")

    def judge(a, b):
        nw = sum(1 for n in ng if sh(M[a][n]) > sh(M[b][n])); ok = nw >= 25 and S[a][1] > S[b][1] and S[a][2] > S[b][2]
        return nw, ("✅ 支持" if ok else ("❌ 證偽" if (nw <= 19 or S[a][0] <= S[b][0]) else "未能判斷"))
    nA, vA = judge("急動 A", "回調 A"); nB, vB = judge("急動 B", "回調 B")
    L += ["", "## #1537 主測試（A 組）", "", f"- 急動 A Sharpe 高過回調 A 嘅市場 {nA}／{len(ng)}；等權組合：全期 {S['急動 A'][0]:.2f} 對 {S['回調 A'][0]:.2f}，前半 {S['急動 A'][1]:.2f} 對 {S['回調 A'][1]:.2f}，後半 {S['急動 A'][2]:.2f} 對 {S['回調 A'][2]:.2f}", f"- 黃金自己：急動 A {sh(M['急動 A']['黃金']):.2f} 對 回調 A {sh(M['回調 A']['黃金']):.2f}", f"- 判決：**{vA}**", "",
          "## #1538 一般有效性（A 組）", "", "| 分組 | 回調 A Sharpe | 急動 A Sharpe | 急動較高？ |", "|---|---|---|---|"]; ca = 0
    for c in ("貴金屬", "股指", "債", "能源＋商品", "外匯"):
        cols = [k for k in ng if PS.CLS5.get(cls[k], cls[k]) == c]; a, b = sh(M["回調 A"][cols].mean(axis=1)), sh(M["急動 A"][cols].mean(axis=1)); ca += b > a; L.append(f"| {c}（{len(cols)}） | {a:.2f} | {b:.2f} | {'✓' if b > a else '✗'} |")
    sd = []
    for lab, D in (("做多", ML), ("做淡", MS_)):
        a, b = sh(D["回調 A"][ng].mean(axis=1)), sh(D["急動 A"][ng].mean(axis=1)); sd.append(b > a); L.append(f"| {lab} | {a:.2f} | {b:.2f} | {'✓' if b > a else '✗'} |")
    cc = S["急動 A"][3] > S["回調 A"][3]; ok38 = ca >= 4 and all(sd) and cc
    L += ["", f"- (a) 類別 {ca}／5；(b) 多空 {'兩邊都係' if all(sd) else '唔係兩邊都係'}；(c) 2021–26 急動 {S['急動 A'][3]:.2f} 對 回調 {S['回調 A'][3]:.2f} → {'✓' if cc else '✗'} → **{'✅ 過' if ok38 else '❌ 未過'}**", "",
          "## #1539 換參數同賺唔賺錢", "", f"- B 組：急動 B 高過回調 B 嘅市場 {nB}／{len(ng)}；等權組合全期 {S['急動 B'][0]:.2f} 對 {S['回調 B'][0]:.2f}，前半 {S['急動 B'][1]:.2f} 對 {S['回調 B'][1]:.2f}，後半 {S['急動 B'][2]:.2f} 對 {S['回調 B'][2]:.2f} → **{'✅ 過' if vB.startswith('✅') else '❌ 未過'}**"]
    s = S["急動 A"]; ok39 = s[0] >= 0.5 and s[1] > 0.3 and s[2] > 0.3 and s[3] > 0.5; bk = [n for n in ng if n in G.BROKER]
    L += [f"- 賺錢（急動 A）：Sharpe {s[0]:.2f}、前後半 {s[1]:.2f}／{s[2]:.2f}、2021–26 {s[3]:.2f} → **{'✅ 合格' if ok39 else '❌ 唔合格'}**", "- 券商有嘅 " + str(len(bk)) + " 個（描述性）：" + "；".join(f"{v} {sh(M[v][bk].mean(axis=1)):.2f}" for v, _ in VS), "",
          "## 逐個市場 Sharpe", "", "| 市場 | 類別 | " + " | ".join(v for v, _ in VS) + " |", "|---|---|---|---|---|---|"]
    for n in sorted(res, key=lambda k: -(sh(M["急動 A"][k]) - sh(M["回調 A"][k]))):
        L.append(f"| {n} | {cls[n]} | " + " | ".join(f"{sh(M[v][n]):.2f}" for v, _ in VS) + " |")
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
