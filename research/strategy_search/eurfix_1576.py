"""[IDEAS #1576–#1578] 假設 H20：歐洲貨幣喺倫敦 11:00–13:00（歐洲央行定盤前）對美元走弱——用未睇過嘅 USDSEK／NOK／PLN／CZK／HUF 驗證；
EURUSD 2003–2004（未睇過嘅年份）；EURUSD 扣成本敏感度。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/eurfix_1576.py → EURFIX_1576.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "EURFIX_1576.md")
NEW = ("USDSEK", "USDNOK", "USDPLN", "USDCZK", "USDHUF")
sh, ts = FX.sh, FX.ts


def mdd(x):
    c = x.cumsum(); return float((c.cummax() - c).max())


def main():
    bp = lambda x: f"{1e4 * x:+.2f} 點子"  # noqa: E731
    W = {}
    for s in NEW:
        try:
            w = FX.window(s, (11, 12))
            if len(w) >= 1000:
                W[s] = w
            else:
                print("數據唔夠：", s, len(w))
        except Exception as exc:  # noqa: BLE001
            print("冇數據：", s, str(exc)[:80])
    W = pd.DataFrame(W); out = ["# #1576–#1578：假設 H20 歐洲貨幣定盤前走弱（倫敦 11:00–13:00）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；做多美元＝做空歐洲貨幣；1 點子＝0.01%；只讀研究", ""]
    if W.shape[1] >= 3:
        P = W.mean(axis=1).dropna(); h = len(P) // 2; P5 = P[P.index >= "2021-11-01"]; npos = int((W.mean() > 0).sum()); ok = P.mean() > 0 and ts(P) >= 3 and P.iloc[:h].mean() > 0 and P.iloc[h:].mean() > 0 and P5.mean() >= P.mean() / 2 and npos >= 0.8 * W.shape[1]
        v = "✅ 支持" if ok else ("❌ 證偽" if P.mean() <= 0 else "未能判斷")
        out += ["## #1576 驗證（未睇過嘅歐洲貨幣）", "", "| 貨幣對 | 起始 | 每日視窗回報（t） | 前半 | 後半 | 最近 5 年（t） |", "|---|---|---|---|---|---|"]
        for c in W:
            x = W[c].dropna(); k = len(x) // 2; x5 = x[x.index >= "2021-11-01"]; out.append(f"| {c} | {x.index[0]:%Y-%m} | {bp(x.mean())}（t {ts(x):+.2f}） | {bp(x.iloc[:k].mean())} | {bp(x.iloc[k:].mean())} | {bp(x5.mean())}（t {ts(x5):+.2f}） |")
        out += [f"| 等權，{len(P)} 日 | {P.index[0]:%Y-%m} | {bp(P.mean())}（t {ts(P):+.2f}） | {bp(P.iloc[:h].mean())}（t {ts(P.iloc[:h]):+.2f}） | {bp(P.iloc[h:].mean())}（t {ts(P.iloc[h:]):+.2f}） | {bp(P5.mean())}（t {ts(P5):+.2f}） |", "", f"- 各自為正 {npos}／{W.shape[1]}；判決：**{v}**", ""]
    else:
        v = "判唔到（有數據嘅貨幣對少過 3 個）"; out += ["## #1576 驗證", "", f"- {v}", ""]
    E = -FX.window("EURUSD_ALL", (11, 12)); old = E[E.index < "2005-01-01"]; v77 = "冇數據" if len(old) < 100 else ("✅ 支持" if (old.mean() > 0 and ts(old) >= 2) else ("❌ 證偽" if old.mean() <= 0 else "未能判斷"))
    out += ["## #1577 EURUSD 喺未睇過嘅年份（2003–2004，做空 EURUSD）", "", (f"- {old.index[0]:%Y-%m}–{old.index[-1]:%Y-%m}，{len(old)} 日：每日 {bp(old.mean())}（t {ts(old):+.2f}）" if len(old) >= 100 else "- 冇足夠數據"), f"- 判決：**{v77}**", ""]
    X = E[E.index >= "2005-01-01"]; cand = v.startswith("✅") and not v77.startswith("❌")
    out += ["## #1578 EURUSD 定盤前做空（倫敦 11:00 沽、13:00 平）", "", f"- 最後判決：**{'候選（有獨立支持；只出提案同影子）' if cand else '放低（冇獨立支持，當係揀出嚟嘅巧合）'}**", "", "| 每個來回成本 | 每日平均 | Sharpe | 前半／後半 | 最近 5 年 | 最大回撤 |", "|---|---|---|---|---|---|"]
    for c in (0.0, 0.00006, 0.00008, 0.00010, 0.00012):
        q = X - c; k = len(q) // 2; out.append(f"| {100 * c:.3f}% | {bp(q.mean())}（t {ts(q):+.2f}） | {sh(q):.2f} | {sh(q.iloc[:k]):.2f}／{sh(q.iloc[k:]):.2f} | {sh(q[q.index >= '2021-11-01']):.2f} | {1e2 * mdd(q):.1f}% |")
    q = X - 0.00008; rk = pd.Series(q.index, index=q.index).groupby(q.index.to_period("M")).rank(ascending=False) <= 3
    out += ["", "- 逐年（扣 0.008%，點子／日）：" + "、".join(f"{y} {1e4 * x.mean():+.1f}" for y, x in q.groupby(q.index.year)), f"- 為正年份：{sum(x.mean() > 0 for _, x in q.groupby(q.index.year))}／{q.index.year.nunique()}",
            f"- 月尾最後 3 個交易日：未扣成本 {bp(X[rk].mean())}（t {ts(X[rk]):+.2f}），扣成本 Sharpe {sh(q[rk]) * np.sqrt(len(q[rk]) / len(q)):.2f}（按全年計）；其他日子未扣成本 {bp(X[~rk].mean())}（t {ts(X[~rk]):+.2f}）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
