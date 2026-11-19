"""[IDEAS #1613] 月尾債券效應：九隻未睇過嘅外國債券 ETF。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/bondext_intl_1613.py → BONDEXT_INTL_1613.md"""
import datetime as dt
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_more_1600 as BM  # noqa: E402

OUT = os.path.join(HERE, "BONDEXT_INTL_1613.md")
ETF = {"歐元區": ("SEGA.L", "IBGM.L", "IBGX.L"), "加拿大": ("XBB.TO", "XLB.TO", "ZFL.TO"), "澳洲": ("IAF.AX", "RGB.AX"), "英國": ("VGOV.L",)}
ts = BM.ts


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    W = pd.DataFrame({tk: BM.win(tk) for g in ETF.values() for tk in g}); P = W.mean(axis=1).dropna(); P5 = P[P.index >= "2021-11"]; npos = int((W.mean() > 0).sum())
    ok = npos >= 7 and ts(P) >= 2.5 and P.mean() > 0 and P5.mean() > 0; v = "✅ 支持" if ok else ("❌ 證偽" if P.mean() <= 0 else "未能判斷")
    out = ["# #1613：月尾債券效應——九隻未睇過嘅外國債券 ETF", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線收市價；窗口＝每月最後 3 個交易日；只讀研究", "", "| 地區 | ETF | 起始 | 月數 | 窗口 3 日回報（t） | 2020 之後（t） |", "|---|---|---|---|---|---|"]
    for g, tks in ETF.items():
        for tk in tks:
            x = W[tk].dropna(); y = x[x.index >= "2020-01"]; out.append(f"| {g} | {tk} | {x.index[0]} | {len(x)} | {pc(x.mean())}（t {ts(x):+.2f}） | {pc(y.mean())}（t {ts(y):+.2f}） |")
    for g, tks in ETF.items():
        if len(tks) > 1:
            x = W[list(tks)].mean(axis=1).dropna(); out.append(f"| {g}等權 | | {x.index[0]} | {len(x)} | {pc(x.mean())}（t {ts(x):+.2f}） | {pc(x[x.index >= '2020-01'].mean())}（t {ts(x[x.index >= '2020-01']):+.2f}） |")
    out += [f"| **九隻等權** | | {P.index[0]} | {len(P)} | {pc(P.mean())}（t {ts(P):+.2f}） | {pc(P[P.index >= '2020-01'].mean())}（t {ts(P[P.index >= '2020-01']):+.2f}） |", "", f"- 為正 {npos}／9；最近 5 年 {pc(P5.mean())}（t {ts(P5):+.2f}）；判決：**{v}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
