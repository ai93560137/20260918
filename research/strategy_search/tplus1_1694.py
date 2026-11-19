"""[IDEAS #1694] 假設 H107：美股 T+1 交收之後，紐約收市前後美元有冇新規律。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/tplus1_1694.py → TPLUS1_1694.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import localfix_1587 as LF  # noqa: E402
import premia_1453 as PM    # noqa: E402

OUT = os.path.join(HERE, "TPLUS1_1694.md")
P = {"EURUSD": -1, "GBPUSD": -1, "AUDUSD": -1, "NZDUSD": -1, "USDJPY": 1, "USDCAD": 1, "USDCHF": 1}
CUT, COST = "2024-05-28", 0.0001


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    H = {h: pd.DataFrame({s: sg * LF.win(s, "America/New_York", (h,)) for s, sg in P.items()}) for h in (14, 15, 16)}; U2 = (H[15] + H[16]); U2 = U2[(U2.index >= "2019-01-01")]; U = U2.mean(axis=1).dropna(); a, b = U[U.index >= CUT], U[U.index < CUT]
    out = ["# #1694：假設 H107 美股 T+1 交收（2024-05-28）之後，紐約 15–17 點美元", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；U＝七個貨幣對等權美元回報（美元升為正）；單位：點子；只讀研究", "",
           "| | 2019-01 至 T+1 前（t，日數） | T+1 之後（t，日數） | 之後 − 之前（Welch t） | 最近 12 個月 |", "|---|---|---|---|---|"]
    def row(lab, x):
        p, q = x[x.index < CUT].dropna(), x[x.index >= CUT].dropna(); out.append(f"| {lab} | {bp(p.mean())}（{ts(p):+.2f}，{len(p)}） | {bp(q.mean())}（{ts(q):+.2f}，{len(q)}） | {bp(q.mean() - p.mean())}（{welch(q, p):+.2f}） | {bp(q[q.index >= '2025-11'].mean())} |")
    row("**籃子 15–17 點**", U)
    for h in (14, 15, 16):
        x = H[h].mean(axis=1); row(f"籃子 {h}–{h + 1} 點", x[x.index >= "2019-01-01"])
    for s in P:
        row(s + "（美元方向）", U2[s])
    sp = PM.series("^GSPC").pct_change(); up = sp.reindex(a.index) > 0; out += ["", f"- T+1 之後：美股升嘅日子 U {bp(a[up].mean())}（t {ts(a[up]):+.2f}）；美股跌嘅日子 {bp(a[~up].mean())}（t {ts(a[~up]):+.2f}）"]
    w = welch(a, b); sg = np.sign(a.mean()); same = sum(np.sign(U2[s][U2.index >= CUT].mean()) == sg for s in P); sup = abs(w) >= 3 and abs(ts(a)) >= 3 and same >= 6; n = sg * a - COST; mon = sup and n.mean() > 0 and ts(n) >= 2 and (sg * a[a.index >= "2025-11"]).mean() > 0
    out += [f"- 同號貨幣對 {same}／7；支持 {'✓' if sup else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現' if mon else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
