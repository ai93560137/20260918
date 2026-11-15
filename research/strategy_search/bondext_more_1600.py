"""[IDEAS #1600–#1602] 月尾債券效應跟進：其他國家、月頭回吐、風險同相關性。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/bondext_more_1600.py → BONDEXT_MORE_1600.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402
import yfix               # noqa: E402

OUT = os.path.join(HERE, "BONDEXT_MORE_1600.md")
FOR = {"加拿大 XGB.TO": "XGB.TO", "澳洲 VGB.AX": "VGB.AX", "德國 EXHB.DE": "EXHB.DE", "瑞士 CSBGC0.SW": "CSBGC0.SW", "日本 2510.T": "2510.T"}


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 else float("nan")


def rets(tk):
    px = PM.series(tk); px = yfix.fix(px) if tk.endswith("=F") else px          # 期貨日期修正（見 yfix.py，11-15）
    r = px.pct_change().dropna(); return r[(r.index <= "2026-10-31") & (r.abs() < 0.08)]


def pos(r):
    """每日：倒數第幾日（0＝月尾日）同月頭第幾日（0＝第 1 日）。"""
    m = pd.Series(r.index.to_period("M"), index=r.index); return m, m.groupby(m).cumcount(ascending=False), m.groupby(m).cumcount()


def win(tk):
    r = rets(tk); m, back, fwd = pos(r); i = back <= 2; return r[i].groupby(m[i]).sum()


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    W = pd.DataFrame({k: win(tk) for k, tk in FOR.items()}); P = W.mean(axis=1).dropna(); npos = int((W.mean() > 0).sum()); ok = P.mean() > 0 and ts(P) >= 2 and npos >= 4; v = "✅ 支持" if ok else ("❌ 證偽" if P.mean() <= 0 else "未能判斷")
    out = ["# #1600–#1602：月尾債券效應跟進", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；窗口＝每月最後 3 個交易日；只讀研究", "", "## #1600 其他國家（本幣國債 ETF）", "", "| ETF | 起始 | 月數 | 窗口 3 日回報（t） | 最近 5 年 |", "|---|---|---|---|---|"]
    for c in W:
        x = W[c].dropna(); out.append(f"| {c} | {x.index[0]} | {len(x)} | {pc(x.mean())}（t {ts(x):+.2f}） | {pc(x[x.index >= '2021-11'].mean())} |")
    out += [f"| **五個等權** | {P.index[0]} | {len(P)} | {pc(P.mean())}（t {ts(P):+.2f}） | {pc(P[P.index >= '2021-11'].mean())}（t {ts(P[P.index >= '2021-11']):+.2f}） |", "", f"- 各自為正 {npos}／5；判決：**{v}**", ""]
    r = rets("ZN=F"); m, back, fwd = pos(r); i = fwd <= 2; f3 = r[i].groupby(m[i]).sum(); f3 = f3[~f3.index.month.isin((3, 6, 9, 12))]; rev = f3.mean() < 0 and ts(f3) <= -2
    out += ["## #1601 月頭回吐（ZN=F，剔除 3、6、9、12 月頭）", "", f"- 下月頭 3 日：{pc(f3.mean())}（t {ts(f3):+.2f}，{len(f3)} 個月）；2009 之後 {pc(f3[f3.index >= '2009-01'].mean())}（t {ts(f3[f3.index >= '2009-01']):+.2f}） → **{'有回吐' if rev else '冇明顯回吐'}**"]
    nr = r[~r.index.month.isin((2, 5, 8, 11, 3, 6, 9, 12))]; mb, bb, ff = pos(nr)
    out += ["- 逐日平均（ZN=F，剔除換月前後月份）：" + "、".join(f"倒數第 {k + 1} 日 {pc(nr[bb == k].mean())}" for k in (5, 4, 3, 2, 1, 0)) + "；" + "、".join(f"月頭第 {k + 1} 日 {pc(nr[ff == k].mean())}" for k in range(5)) + f"；全部日子平均 {pc(nr.mean())}", ""]
    out += ["## #1602 風險同相關性（描述性）", ""]
    spx, gold = rets("^GSPC"), rets("GC=F")
    for lab, tk, drop in (("ZN=F（剔除換月月份）", "ZN=F", True), ("IEF", "IEF", False)):
        w = win(tk); w = w[~w.index.month.isin((2, 5, 8, 11))] if drop else w; cum = w.cumsum(); dd = (cum.cummax() - cum).max(); ws, wg = win("^GSPC").reindex(w.index), win("GC=F").reindex(w.index)
        out.append(f"- {lab}：{len(w)} 個月；平均 {pc(w.mean())}、標準差 {pc(w.std())}；最差一次 {pc(w.min())}（{w.idxmin()}）；5% 分位 {pc(w.quantile(0.05))}；最大回撤 {pc(dd)}；同一窗口同標普相關 {w.corr(ws):+.2f}、同黃金相關 {w.corr(wg):+.2f}")
    w = win("IEF"); s = PM.series("^GSPC"); b = PM.series("IEF"); sig = {}
    for mth in w.index:
        d0 = mth.start_time; ss = s[(s.index >= d0 - pd.Timedelta(days=40)) & (s.index <= mth.end_time)]; bb_ = b[(b.index >= d0 - pd.Timedelta(days=40)) & (b.index <= mth.end_time)]
        sm, bm = ss[ss.index >= d0], bb_[bb_.index >= d0]; sp, bp_ = ss[ss.index < d0], bb_[bb_.index < d0]
        if len(sm) > 8 and len(bm) > 8 and len(sp) and len(bp_):
            sig[mth] = (sm.iloc[-4] / sp.iloc[-1] - 1) - (bm.iloc[-4] / bp_.iloc[-1] - 1)
    sig = pd.Series(sig); a, c = w[sig[sig > 0].index], w[sig[sig <= 0].index]
    out += [f"- IEF 窗口回報，按窗口之前當月「標普 − IEF」分：股票跑贏月份 {pc(a.mean())}（t {ts(a):+.2f}，{len(a)}）；股票跑輸月份 {pc(c.mean())}（t {ts(c):+.2f}，{len(c)}）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
