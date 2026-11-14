"""[IDEAS #1526] 假設 H5（估值錨）：冇估值錨嘅資產（貴金屬、外匯、能源、商品、比特幣）趨勢跟隨回報高過有估值錨嘅資產（股指、債）。
規格同門檻以 IDEAS 預先登記為準（11-14 UTC，跑之前 commit）。用法：python3 research/strategy_search/anchor_1526.py → research/strategy_search/ANCHOR_1526.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import persist_1523 as PS    # noqa: E402
import premia_1453 as PM     # noqa: E402

OUT = os.path.join(HERE, "ANCHOR_1526.md")
ANCH = ("股指", "債")


def main():
    S, cls = PS.strat(); S = S.dropna(how="all"); f = lambda x: f"{100 * x.mean():+.3f}%（t {PM.tstat(x):+.2f}）"  # noqa: E731
    grp = lambda cols: S[cols].mean(axis=1).dropna()  # noqa: E731
    non = [n for n in S.columns if cls[n] not in ANCH]; anc = [n for n in S.columns if cls[n] in ANCH]
    N, A = grp(non), grp(anc); k = N.index.intersection(A.index); N, A = N[k], A[k]; D = N - A; a, b = PS.halves(D)
    ok = D.mean() > 0 and PM.tstat(D) >= 2.0 and a.mean() > 0 and b.mean() > 0 and PM.tstat(N) >= 2.0; v = "✅ 支持" if ok else ("❌ 證偽" if D.mean() <= 0 else "未能判斷（方向啱但未過門檻）")
    L = ["# #1526：假設 H5 估值錨（39 個市場，2006–2026）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；{k[0]:%Y-%m}–{k[-1]:%Y-%m}，{len(k)} 個月；冇錨 {len(non)} 個市場、有錨 {len(anc)} 個；策略同 #1523；只讀研究", "",
         "## 主測試", "", f"- 冇錨組 N：{f(N)}（年化 Sharpe {PS.sh(N):.2f}）；有錨組 A：{f(A)}（Sharpe {PS.sh(A):.2f}）", f"- 差 D＝N − A：{f(D)}；前半 {f(a)}、後半 {f(b)}", f"- 判決：**{v}**", "",
         "## 分類同逐個市場", "", "| 類別 | 市場數 | 趨勢策略每月平均（t） | 年化 Sharpe | 2021–26 Sharpe |", "|---|---|---|---|---|"]
    cpos = 0
    for c in ("貴金屬", "外匯", "能源＋商品", "加密", "股指", "債"):
        cols = [n for n in S.columns if (PS.CLS5.get(cls[n], cls[n]) == c)]
        x = grp(cols); L.append(f"| {c} | {len(cols)} | {f(x)} | {PS.sh(x):.2f} | {PS.sh(x[x.index.year >= 2021]):.2f} |")
        if c in ("貴金屬", "外匯", "能源＋商品", "加密"):
            cpos += int(x.mean() > 0)
    per = S.mean().sort_values(ascending=False)
    L += ["", "- 逐個市場每月平均（%）：" + "、".join(f"{n} {100 * v_:+.2f}" for n, v_ in per.items()), "", "## 一般有效性", ""]
    d1 = grp([n for n in non if n not in ("黃金", "白銀")]).reindex(k) - A; d2 = grp([n for n in non if cls[n] not in ("能源", "商品")]).reindex(k) - A
    g = d1.mean() > 0 and d2.mean() > 0 and cpos >= 3
    L += [f"- (a) 剔走黃金白銀：D {f(d1.dropna())} → {'✓' if d1.mean() > 0 else '✗'}", f"- (b) 剔走能源同商品：D {f(d2.dropna())} → {'✓' if d2.mean() > 0 else '✗'}", f"- (c) 冇錨組四類入面為正 {cpos}／4 → {'✓' if cpos >= 3 else '✗'}",
          f"- **{'✅ 有一般有效性' if g else '❌ 一般有效性未過'}**", "", "## 賺唔賺錢", "",
          f"- 冇錨組趨勢組合：年化 {100 * N.mean() * 12:+.2f}%、Sharpe {PS.sh(N):.2f}、2021–26 Sharpe {PS.sh(N[N.index.year >= 2021]):.2f}、最大回落 {100 * PS.mdd(N):.1f}% → {'✅ 值得做真倉口徑' if PS.sh(N) >= 0.5 and PS.sh(N[N.index.year >= 2021]) > 0.5 else '❌ 未夠'}", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
