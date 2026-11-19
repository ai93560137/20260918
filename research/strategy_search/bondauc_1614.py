"""[IDEAS #1614] 月尾債券效應係咪月底 2／5／7 年期拍賣之後嘅回落。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/bondauc_1614.py → BONDAUC_1614.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import auction_1610 as AU  # noqa: E402
import bondext_1598 as B0  # noqa: E402

OUT = os.path.join(HERE, "BONDAUC_1614.md")


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    b = lambda x: f"{100 * x:+.2f} 基點"  # noqa: E731
    A = AU.auctions(); A = A[A.security_term.astype(str).str.match(r"^(2-Year|5-Year|7-Year|1-Year 1[01]-Month|4-Year 1[01]-Month|6-Year 1[01]-Month)")]; ad = pd.DatetimeIndex(sorted(set(A.auction_date)))
    out = ["# #1614：月尾債券效應係咪月底拍賣之後嘅回落", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED 孳息 1990-01–2026-10；2／5／7 年期拍賣 {len(ad)} 個拍賣日；A 組＝最後一次拍賣 ≤ 倒數第 7 個交易日（或者冇）；B 組＝倒數第 6 個交易日或之後；只讀研究", "",
           "| 年期 | A 組（拍賣早已做完；t，月數） | B 組（拍賣貼近月尾；t，月數） | B − A Welch t |", "|---|---|---|---|"]
    R = {}
    for i in ("DGS5", "DGS10", "DGS30"):
        dy = B0.fred(i).diff().dropna(); dy = dy[dy.index >= "1990-01-01"]; ga, gb = {}, {}
        for m, x in dy.groupby(dy.index.to_period("M")):
            if len(x) < 12:
                continue
            w = x.iloc[-3:].sum(); a = ad[(ad >= x.index[0]) & (ad <= x.index[-1])]
            late = len(a) and a[-1] >= x.index[-6]
            (gb if late else ga)[m] = w
        ga, gb = pd.Series(ga), pd.Series(gb); R[i] = (ga, gb); out.append(f"| {i[3:]} 年 | {b(ga.mean())}（t {ts(ga):+.2f}，{len(ga)}） | {b(gb.mean())}（t {ts(gb):+.2f}，{len(gb)}） | {welch(gb, ga):+.2f} |")
    ga, gb = R["DGS10"]
    if len(ga) < 40:
        v = "判唔到（A 組月份太少）"
    elif ga.mean() < 0 and ts(ga) <= -2 and abs(ga.mean()) >= abs(gb.mean()) / 2:
        v = "唔係拍賣回落（冇貼近月尾嘅拍賣都一樣有）"
    elif ga.mean() >= gb.mean() / 4 and welch(gb, ga) <= -2:
        v = "主要係拍賣回落"
    else:
        v = "未能判斷"
    out += ["", f"- 判決（10 年期）：**{v}**", "- A 組按年代（10 年期，基點〔月數〕）：" + "、".join(f"{y}s {100 * x.mean():+.2f}〔{len(x)}〕" for y, x in ga.groupby((ga.index.year // 10) * 10)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
