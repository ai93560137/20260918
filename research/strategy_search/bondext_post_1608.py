"""[IDEAS #1608] 月尾債券效應：2020-01 之後仲剩幾多（描述性）。用法：python3 research/strategy_search/bondext_post_1608.py → BONDEXT_POST_1608.md"""
import datetime as dt
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_1598 as B0       # noqa: E402
import bondext_more_1600 as BM  # noqa: E402

OUT = os.path.join(HERE, "BONDEXT_POST_1608.md")
ts = BM.ts


def main():
    out = ["# #1608：月尾債券效應——2020-01 之後仲剩幾多（描述性）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；窗口＝每月最後 3 個交易日；孳息單位基點（負＝債價升），價格單位 %；只讀研究", "",
           "| 工具 | 2019-12 或之前（t） | 2020-01 之後（t，月數） | 之後÷之前 | 之後扣 0.04% | 之後為正月份 |", "|---|---|---|---|---|---|"]
    for i in ("DGS5", "DGS10", "DGS30"):
        w = B0.parts(i)[2]; a, b = w[w.index < "2020-01"], w[w.index >= "2020-01"]
        out.append(f"| FRED {i[3:]} 年孳息 | {100 * a.mean():+.2f} 基點（{ts(a):+.2f}） | {100 * b.mean():+.2f} 基點（{ts(b):+.2f}，{len(b)}） | {b.mean() / a.mean():.2f} | — | {100 * (b < 0).mean():.0f}%（孳息跌） |")
    W = {"ZN=F（剔除換月月份）": BM.win("ZN=F"), "IEF": BM.win("IEF"), "TLT": BM.win("TLT"), "AGG": BM.win("AGG"), "五國國債 ETF 等權": pd.DataFrame({k: BM.win(tk) for k, tk in BM.FOR.items()}).mean(axis=1).dropna()}
    W["ZN=F（剔除換月月份）"] = W["ZN=F（剔除換月月份）"][~W["ZN=F（剔除換月月份）"].index.month.isin((2, 5, 8, 11))]
    for k, w in W.items():
        a, b = w[w.index < "2020-01"], w[w.index >= "2020-01"]; n = b - 0.0004
        out.append(f"| {k} | {100 * a.mean():+.3f}%（{ts(a):+.2f}） | {100 * b.mean():+.3f}%（{ts(b):+.2f}，{len(b)}） | {b.mean() / a.mean():.2f} | {100 * n.mean():+.3f}%（t {ts(n):+.2f}） | {100 * (b > 0).mean():.0f}% |")
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
