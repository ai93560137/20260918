"""[IDEAS #1606] 月尾債券效應喺其他債券類別（美國債券 ETF）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/bondext_cls_1606.py → BONDEXT_CLS_1606.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_more_1600 as BM  # noqa: E402

OUT = os.path.join(HERE, "BONDEXT_CLS_1606.md")
ETF = {"AGG 綜合": "AGG", "LQD 投資級公司債": "LQD", "HYG 高收益": "HYG", "MUB 市政債": "MUB", "TIP 抗通脹": "TIP", "EMB 新興市場美元債": "EMB", "SHY 1–3 年國債": "SHY", "BNDX 國際債（對沖）": "BNDX"}
ts = BM.ts


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    W = pd.DataFrame({k: BM.win(tk) for k, tk in ETF.items()}); ief = BM.win("IEF"); P = W.mean(axis=1).dropna(); npos = int((W.mean() > 0).sum())
    ok = npos >= 6 and ts(P) >= 2.5 and P.mean() > 0; v = "✅ 支持" if ok else ("❌ 證偽" if P.mean() <= 0 else "未能判斷")
    out = ["# #1606：月尾債券效應喺其他債券類別", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線收市價；窗口＝每月最後 3 個交易日；只讀研究", "", "| ETF | 起始 | 月數 | 窗口 3 日回報（t） | 最近 5 年 | 對 IEF 嘅啤打 | 扣除國債部分後（t） |", "|---|---|---|---|---|---|---|"]
    for c in W:
        x = W[c].dropna(); j = x.index.intersection(ief.index); X = np.column_stack([np.ones(len(j)), ief[j].values]); be = np.linalg.lstsq(X, x[j].values, rcond=None)[0]; e = x[j] - be[1] * ief[j]
        out.append(f"| {c} | {x.index[0]} | {len(x)} | {pc(x.mean())}（t {ts(x):+.2f}） | {pc(x[x.index >= '2021-11'].mean())} | {be[1]:.2f} | {pc(e.mean())}（t {ts(e):+.2f}） |")
    out += [f"| **八隻等權** | {P.index[0]} | {len(P)} | {pc(P.mean())}（t {ts(P):+.2f}） | {pc(P[P.index >= '2021-11'].mean())}（t {ts(P[P.index >= '2021-11']):+.2f}） | | |", "", f"- 為正 {npos}／8；判決：**{v}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
