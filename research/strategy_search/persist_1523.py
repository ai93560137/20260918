"""[IDEAS #1523–#1525] 假設 H4：趨勢可持續性（一個市場近幾年趨勢跟隨嘅成績預測之後嘅成績），39 個市場、2006–2026。
規格同門檻以 IDEAS 預先登記為準（11-14 UTC，跑之前 commit）。用法：python3 research/strategy_search/persist_1523.py → research/strategy_search/PERSIST_1523.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import direction_1445 as DR  # noqa: E402
import premia_1453 as PM     # noqa: E402

OUT = os.path.join(HERE, "PERSIST_1523.md")
FX = [("外匯", n, tk) for n, tk in (("EURUSD", "EURUSD=X"), ("GBPUSD", "GBPUSD=X"), ("USDJPY", "JPY=X"), ("USDCHF", "CHF=X"), ("USDCAD", "CAD=X"), ("AUDUSD", "AUDUSD=X"), ("NZDUSD", "NZDUSD=X"), ("EURJPY", "EURJPY=X"), ("GBPJPY", "GBPJPY=X"))]
START, END, COST, TV = "2006-01-31", "2026-10-31", 0.0005, 0.10
CLS5 = {"貴金屬": "貴金屬", "股指": "股指", "債": "債", "能源": "能源＋商品", "商品": "能源＋商品", "外匯": "外匯"}


def strat():
    """每個市場標準趨勢策略嘅每月回報（12 個月方向、60 日波幅調到 10%、成本 0.05%）。"""
    P, V, cls = {}, {}, {}
    for cat, name, tk in [(c, n, t) for c, n, t, _ in DR.MK] + FX:
        s = PM.series(tk)
        if s is None:
            continue
        r = s.pct_change(); P[name] = s.resample("ME").last(); V[name] = (r.rolling(60).std() * np.sqrt(252)).resample("ME").last(); cls[name] = cat
    P, V = pd.DataFrame(P), pd.DataFrame(V); P = P[(P.index >= "2005-01-01") & (P.index <= END)]; V = V.reindex(P.index)
    R = P.pct_change(); R = R.where(R.abs() < 1.0); W = (np.sign(P / P.shift(12) - 1) * (TV / V)).clip(-5, 5); Wl = W.shift(1)
    S = Wl * R - (Wl - Wl.shift(1)).abs() * COST; return S[(S.index >= START)], cls


def sorts(S, look, cols=None, frac=1 / 3, minn=6):
    """每月按過去 look 個月 Sharpe 排名；回傳（T 組合、B 組合、每月 T 成員）。"""
    X = S if cols is None else S[cols]; m = X.rolling(look, min_periods=look).mean(); sd = X.rolling(look, min_periods=look).std(); sh = (m / sd).shift(1)
    T, B, mem = {}, {}, {}
    for d in X.index:
        v = sh.loc[d].dropna(); v = v[X.loc[d, v.index].notna()]
        if len(v) < minn:
            continue
        k = max(1, int(round(len(v) * frac))); o = v.sort_values(); T[d] = X.loc[d, o.index[-k:]].mean(); B[d] = X.loc[d, o.index[:k]].mean(); mem[d] = list(o.index[-k:])
    return pd.Series(T), pd.Series(B), mem


def sh(x):
    return float(x.mean() / x.std() * np.sqrt(12)) if x.std() > 0 else 0.0


def halves(x):
    h = len(x) // 2; return x.iloc[:h], x.iloc[h:]


def mdd(x):
    c = (1 + x).cumprod(); return float((c / c.cummax() - 1).min())


def main():
    S, cls = strat(); f = lambda x: f"{100 * x.mean():+.3f}%（t {PM.tstat(x):+.2f}）"  # noqa: E731
    L = ["# #1523–#1525：假設 H4 趨勢可持續性（39 個市場，2006–2026）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；有數據嘅市場 {S.shape[1]} 個；每個市場標準趨勢策略（12 個月方向、波幅調到年化 10%、成本 0.05%）；只讀研究",
         f"- 各市場趨勢策略全期每月平均：為正 {(S.mean() > 0).sum()}／{S.shape[1]}；所有市場等權 {f(S.mean(axis=1).dropna())}", ""]
    # ---- 1523
    T, B, mem = sorts(S, 36); sp = (T - B).dropna(); a, b = halves(sp); ok23 = sp.mean() > 0 and PM.tstat(sp) >= 2.0 and a.mean() > 0 and b.mean() > 0
    v23 = "✅ 支持" if ok23 else ("❌ 證偽" if sp.mean() <= 0 else "未能判斷（方向啱但未過門檻）")
    L += ["## #1523 主測試：過去 36 個月趨勢成績最好三分一 − 最差三分一", "", f"- {sp.index[0]:%Y-%m}–{sp.index[-1]:%Y-%m}，{len(sp)} 個月：最好三分一 {f(T.reindex(sp.index))}、最差三分一 {f(B.reindex(sp.index))}；差 {f(sp)}；前半 {f(a)}、後半 {f(b)}",
          f"- 判決：**{v23}**", ""]
    # ---- 1524
    L += ["## #1524 外部同一般有效性", "", "| 檢查 | 結果 |", "|---|---|"]; cl = {}; pos = 0
    for c in sorted(set(CLS5.values())):
        cols = [n for n in S.columns if CLS5.get(cls[n]) == c]
        if len(cols) < 4:
            continue
        t_, b_, _ = sorts(S, 36, cols, 0.5, 4); x = (t_ - b_).dropna(); cl[c] = x; pos += int(x.mean() > 0); L.append(f"| (a) {c}（{len(cols)} 個市場）上半 − 下半 | {f(x)} |")
    pool = pd.DataFrame(cl).mean(axis=1).dropna(); oka = pos >= 4 and PM.tstat(pool) >= 2.0
    L.append(f"| (a) 五類合併 | {f(pool)}；為正 {pos}／{len(cl)} 類 → {'✓' if oka else '✗'} |")
    rb = {}
    for k in (24, 60):
        t_, b_, _ = sorts(S, k); rb[k] = (t_ - b_).dropna(); L.append(f"| (b) 排名窗口 {k} 個月 | {f(rb[k])} |")
    okb = all(v.mean() > 0 for v in rb.values())
    ng = [n for n in S.columns if n not in ("黃金", "白銀")]; t_, b_, _ = sorts(S, 36, ng); xc = (t_ - b_).dropna(); okc = xc.mean() > 0
    ne = [n for n in S.columns if cls[n] not in ("能源", "商品")]; t_, b_, _ = sorts(S, 36, ne); xd = (t_ - b_).dropna(); okd = xd.mean() > 0
    L += [f"| (c) 剔走黃金、白銀 | {f(xc)} → {'✓' if okc else '✗'} |", f"| (d) 剔走能源、商品 | {f(xd)} → {'✓' if okd else '✗'} |", "",
          f"- (a) {'✓' if oka else '✗'}　(b) {'✓' if okb else '✗'}　(c) {'✓' if okc else '✗'}　(d) {'✓' if okd else '✗'} → **{'✅ 有一般有效性' if oka and okb and okc and okd else '❌ 一般有效性未過'}**", ""]
    # ---- 1525
    Tm = T.reindex(sp.index); A = S.mean(axis=1).reindex(sp.index); ta, tb = halves(Tm); aa, ab = halves(A); rec = Tm[Tm.index.year >= 2021]
    ok25 = sh(Tm) >= 1.2 * sh(A) and sh(ta) > sh(aa) and sh(tb) > sh(ab) and sh(rec) > 0.5
    gold = pd.Series({d: "黃金" in m for d, m in mem.items()}).reindex(sp.index).fillna(False)
    L += ["## #1525 賺唔賺錢：只做趨勢成績最好三分一市場（T）對 全部市場等權（ALL）", "", "| 組合 | 年化回報 | 年化 Sharpe | 前半／後半 Sharpe | 2021–26 Sharpe | 最大回落 |", "|---|---|---|---|---|---|",
          f"| T | {100 * Tm.mean() * 12:+.2f}% | {sh(Tm):.2f} | {sh(ta):.2f}／{sh(tb):.2f} | {sh(rec):.2f} | {100 * mdd(Tm):.1f}% |",
          f"| ALL | {100 * A.mean() * 12:+.2f}% | {sh(A):.2f} | {sh(aa):.2f}／{sh(ab):.2f} | {sh(A[A.index.year >= 2021]):.2f} | {100 * mdd(A):.1f}% |", "",
          "- 逐年回報（T／ALL）：" + "、".join(f"{y} {100 * Tm[Tm.index.year == y].sum():+.1f}%／{100 * A[A.index.year == y].sum():+.1f}%" for y in sorted(set(Tm.index.year))),
          "- 黃金入選最好三分一嘅月份比例（逐年）：" + "、".join(f"{y} {100 * gold[gold.index.year == y].mean():.0f}%" for y in sorted(set(gold.index.year))),
          "- 最近一個月入選市場：" + "、".join(mem[sp.index[-1]]), f"- 判決：**{'✅ 合格' if ok25 else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
