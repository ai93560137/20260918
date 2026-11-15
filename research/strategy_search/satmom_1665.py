"""[IDEAS #1665] 假設 H78：加密貨幣「星期四五走勢 → 星期六順方向」。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/satmom_1665.py → SATMOM_1665.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wkmom_1664 as W  # noqa: E402

OUT = os.path.join(HERE, "SATMOM_1665.md")
COST = 0.0010
NEW = {"萊特幣": "LTC-USD", "瑞波幣": "XRP-USD", "狗狗幣": "DOGE-USD", "幣安幣": "BNB-USD", "艾達幣": "ADA-USD", "Solana": "SOL-USD"}
ts = W.ts


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1665：假設 H78 加密貨幣「星期四五走勢 → 星期六順方向」", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線（UTC 00:00 收市）；訊號＝星期四＋五回報正負號（|合計| ≥ 1%）；X＝訊號 × 星期六回報；成本 {100 * COST:.2f}%；只讀研究", "",
           "| 幣 | 期間 | 次數 | 順勢 X（t） | 勝率 | 超額（t） | 2022–2026（t） | 最近 2 年 |", "|---|---|---|---|---|---|---|---|"]
    X, E = {}, {}
    for n, tk in NEW.items():
        try:
            J = W.table(W.daily(tk), 5)
        except Exception as exc:  # noqa: BLE001
            out.append(f"| {n} | 冇數據 {str(exc)[:40]} | | | | | | |"); continue
        X[n], E[n] = J.x, J.e; b = J[J.index >= "2022"].x; l2 = J[J.index >= "2024-11"].x
        out.append(f"| {n} | {J.index[0]:%Y-%m}–{J.index[-1]:%Y-%m} | {len(J)} | {pc(J.x.mean())}（{ts(J.x):+.2f}） | {100 * (J.x > 0).mean():.0f}% | {pc(J.e.mean())}（{ts(J.e):+.2f}） | {pc(b.mean())}（{ts(b):+.2f}） | {pc(l2.mean())} |")
    P = pd.DataFrame(X).mean(axis=1).dropna(); PE = pd.DataFrame(E).mean(axis=1).dropna(); a, b, l2 = P[P.index < "2022"], P[P.index >= "2022"], P[P.index >= "2024-11"]
    out.append(f"| **六隻等權** | {P.index[0]:%Y-%m}–{P.index[-1]:%Y-%m} | {len(P)} | {pc(P.mean())}（{ts(P):+.2f}） | {100 * (P > 0).mean():.0f}% | {pc(PE.mean())}（{ts(PE):+.2f}） | {pc(b.mean())}（{ts(b):+.2f}） | {pc(l2.mean())} |")
    B = W.table(W.daily("BTC-USD"), 5); seg = [B[(B.index >= lo) & (B.index < hi)].x for lo, hi in (("2014", "2018"), ("2018", "2022"), ("2022", "2027"))]
    out += ["", "- 比特幣分段：" + "、".join(f"{lab} {pc(x.mean())}（t {ts(x):+.2f}，{len(x)}）" for lab, x in zip(("2014–2017", "2018–2021", "2022–2026"), seg)) + f"；最近 2 年 {pc(B[B.index >= '2024-11'].x.mean())}"]
    npos = sum(x.mean() > 0 for x in X.values()); sup = P.mean() > 0 and ts(P) >= 3 and npos >= 5 and all(x.mean() > 0 for x in seg); exc = ts(PE) >= 2.5; keep = b.mean() >= 0.75 * a.mean(); mon = sup and exc and (P - COST).mean() > 0 and ts(P - COST) >= 2 and (l2 - COST).mean() > 0
    out += [f"- 為正 {npos}／{len(X)}；支持 {'✓' if sup else '✗'}；超額 {'✓' if exc else '✗'}；冇減弱 {'✓' if keep else '✗'}（2022 後 {pc(b.mean())} 對之前 {pc(a.mean())}）；賺錢 {'✓' if mon else '✗'}（扣成本 {pc((P - COST).mean())}，t {ts(P - COST):+.2f}）",
            f"- 判決：**{'✅ 有發現（只出影子提案）' if (mon and keep) else ('✅ 統計上支持，但減弱或者賺錢未過' if sup else ('❌ 證偽' if P.mean() <= 0 else '❌ 冇發現'))}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
