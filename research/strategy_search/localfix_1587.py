"""[IDEAS #1587–#1589] 假設 H24：本地官方定盤前兩個鐘，本地貨幣對美元走弱（九個國家、各自本地鐘）。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/localfix_1587.py → LOCALFIX_1587.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "LOCALFIX_1587.md")
# 貨幣對: (時區, 視窗兩個鐘, 做多美元方向, 每個來回成本, 定盤有效至, 備註)
SPEC = {"USDPLN": ("Europe/Warsaw", (9, 10), 1, 0.00030, None, ""), "USDHUF": ("Europe/Budapest", (9, 10), 1, 0.00030, None, ""),
        "USDCAD": ("America/New_York", (10, 11), 1, 0.00010, "2017-04-28", "部分睇過"), "AUDUSD": ("Australia/Sydney", (14, 15), -1, 0.00008, None, "部分睇過"),
        "NZDUSD": ("Pacific/Auckland", (9, 10), -1, 0.00010, "2015-04-30", "部分睇過"), "USDSGD": ("Asia/Singapore", (9, 10), 1, 0.00020, None, ""),
        "USDZAR": ("Africa/Johannesburg", (8, 9), 1, 0.00040, None, ""), "USDMXN": ("America/Mexico_City", (10, 11), 1, 0.00040, None, ""),
        "USDILS": ("Asia/Jerusalem", (12, 13), 1, 0.00040, None, "")}


def win(sym, tz, hours, shift=0):
    s, _ = FX.load(sym); loc = s.index.tz_convert(tz); df = pd.DataFrame({"r": s.values, "h": loc.hour, "d": loc.normalize().tz_localize(None)}); hs = [h + shift for h in hours]
    x = df[df.h.isin(hs)]; g = x.groupby("d"); w = g.r.sum()[g.r.count() == len(hs)]
    return w[(w.index <= "2026-10-31") & (w.index.dayofweek < 5)]


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 50 and x.std() > 0 else float("nan")


def sh(x):
    x = x.dropna(); return float(x.mean() / x.std() * np.sqrt(252)) if len(x) > 50 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f} 點子"  # noqa: E731
    W, POST, AFT = {}, {}, {}
    for s, (tz, hrs, sg, cost, until, _) in SPEC.items():
        w = sg * win(s, tz, hrs); a = sg * win(s, tz, hrs, 2)
        if until:
            POST[s] = w[w.index > until]; w = w[w.index <= until]; a = a[a.index <= until]
        W[s] = w; AFT[s] = a
    W = pd.DataFrame(W); P = W.mean(axis=1).dropna(); h = len(P) // 2; P5 = P[P.index >= "2021-11-01"]; npos = int((W.mean() > 0).sum())
    ok = P.mean() > 0 and ts(P) >= 3 and P.iloc[:h].mean() > 0 and P.iloc[h:].mean() > 0 and P5.mean() >= P.mean() / 2 and npos >= 7
    v = "✅ 支持" if ok else ("❌ 證偽" if P.mean() <= 0 else "未能判斷")
    out = ["# #1587–#1589：假設 H24 本地官方定盤前，本地貨幣對美元走弱", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；視窗＝本地定盤前兩個完整鐘；回報一律按「做多美元」方向；1 點子＝0.01%；只讀研究", "",
           "## #1587 驗證", "", "| 貨幣對 | 本地視窗 | 期間 | 每日（t） | 前半 | 後半 | 最近 5 年（t） | 定盤後兩個鐘（t） | 備註 |", "|---|---|---|---|---|---|---|---|---|"]
    for c in W:
        x = W[c].dropna(); k = len(x) // 2; x5 = x[x.index >= "2021-11-01"]; tz, hrs, *_r = SPEC[c]; a = AFT[c].dropna()
        out.append(f"| {c} | {tz.split('/')[1]} {hrs[0]}–{hrs[1] + 1} 點 | {x.index[0]:%Y-%m}–{x.index[-1]:%Y-%m} | {bp(x.mean())}（t {ts(x):+.2f}） | {bp(x.iloc[:k].mean())} | {bp(x.iloc[k:].mean())} | " + (f"{bp(x5.mean())}（t {ts(x5):+.2f}）" if len(x5) > 50 else "—") + f" | {bp(a.mean())}（t {ts(a):+.2f}） | {SPEC[c][5]} |")
    out += [f"| **等權，{len(P)} 日** | | {P.index[0]:%Y-%m}–{P.index[-1]:%Y-%m} | {bp(P.mean())}（t {ts(P):+.2f}） | {bp(P.iloc[:h].mean())}（t {ts(P.iloc[:h]):+.2f}） | {bp(P.iloc[h:].mean())}（t {ts(P.iloc[h:]):+.2f}） | {bp(P5.mean())}（t {ts(P5):+.2f}） | | |"]
    cl = [c for c in W if not SPEC[c][5]]; Pc = W[cl].mean(axis=1).dropna(); out += [f"| 只計完全未睇過嘅 {len(cl)} 個 | | | {bp(Pc.mean())}（t {ts(Pc):+.2f}） | | | {bp(Pc[Pc.index >= '2021-11-01'].mean())}（t {ts(Pc[Pc.index >= '2021-11-01']):+.2f}） | | |", "", f"- 各自為正 {npos}／{W.shape[1]}；判決：**{v}**", "",
            "## #1588 定盤取消嘅自然實驗", "", "| 貨幣對 | 取消前（t） | 取消後（t） | 判決 |", "|---|---|---|---|"]
    for c, q in POST.items():
        x = W[c].dropna(); vv = "支持定盤機制" if (x.mean() > 0 and ts(x) >= 2 and q.mean() <= x.mean() / 2) else "唔支持"
        out.append(f"| {c} | {bp(x.mean())}（t {ts(x):+.2f}，{len(x)} 日） | {bp(q.mean())}（t {ts(q):+.2f}，{len(q)} 日） | **{vv}** |")
    N = pd.DataFrame({c: W[c] - SPEC[c][3] for c in W}); Q = N.mean(axis=1).dropna(); k = len(Q) // 2; Q5 = Q[Q.index >= "2021-11-01"]; ok89 = v.startswith("✅") and sh(Q) >= 1.0 and sh(Q5) > 0.5
    out += ["", "## #1589 扣成本", "", "| | 每日平均（t） | Sharpe | 前半／後半 | 最近 5 年 |", "|---|---|---|---|---|", f"| 未扣成本 | {bp(P.mean())}（t {ts(P):+.2f}） | {sh(P):.2f} | {sh(P.iloc[:h]):.2f}／{sh(P.iloc[h:]):.2f} | {sh(P5):.2f} |",
            f"| 扣成本 | {bp(Q.mean())}（t {ts(Q):+.2f}） | {sh(Q):.2f} | {sh(Q.iloc[:k]):.2f}／{sh(Q.iloc[k:]):.2f} | {sh(Q5):.2f} |", "", "- 各自扣成本 Sharpe：" + "、".join(f"{c} {sh(N[c]):.2f}" for c in N), f"- 判決：**{'✅ 合格' if ok89 else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
