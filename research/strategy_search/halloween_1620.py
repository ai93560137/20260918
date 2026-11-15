"""[IDEAS #1620] 假設 H35：「五月沽貨」——11–4 月強過 5–10 月，2003-05 之後樣本外，八個指數。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/halloween_1620.py → HALLOWEEN_1620.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_1598 as B0  # noqa: E402
import premia_1453 as PM   # noqa: E402

OUT = os.path.join(HERE, "HALLOWEEN_1620.md")
IDX = ["^GSPC", "^NDX", "^GDAXI", "^FTSE", "^FCHI", "^N225", "^AXJO", "^GSPTSE"]


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    M = pd.DataFrame({tk: PM.series(tk).resample("ME").last().pct_change() for tk in IDX}); M = M[(M.index >= "1990-01-31") & (M.index <= "2026-10-31")]; win = M.index.month.isin((11, 12, 1, 2, 3, 4))
    tb = B0.fred("TB3MS").resample("ME").last() / 1200
    out = ["# #1620：假設 H35「五月沽貨」（11–4 月 對 5–10 月）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 指數月回報（價格指數，未計股息）；樣本外 2003-05–2026-10；只讀研究", "",
           "| 指數 | 1990–2003-04：冬 − 夏（每月） | 樣本外：冬半年每月 | 夏半年每月 | 差（Welch t） | 最近 10 年差 |", "|---|---|---|---|---|---|"]
    npos = 0
    for tk in IDX:
        x = M[tk].dropna(); w = pd.Series(x.index.month.isin((11, 12, 1, 2, 3, 4)), index=x.index); o = x[x.index < "2003-05-01"]; n = x[x.index >= "2003-05-01"]; y = x[x.index >= "2016-11-01"]; d = n[w[n.index]].mean() - n[~w[n.index]].mean(); npos += d > 0
        out.append(f"| {tk} | {pc(o[w[o.index]].mean() - o[~w[o.index]].mean())} | {pc(n[w[n.index]].mean())} | {pc(n[~w[n.index]].mean())} | {pc(d)}（t {welch(n[w[n.index]], n[~w[n.index]]):+.2f}） | {pc(y[w[y.index]].mean() - y[~w[y.index]].mean())} |")
    P = M.mean(axis=1); n = P[P.index >= "2003-05-01"]; w = pd.Series(n.index.month.isin((11, 12, 1, 2, 3, 4)), index=n.index); y = n[n.index >= "2016-11-01"]; d = n[w].mean() - n[~w].mean(); d10 = y[w[y.index]].mean() - y[~w[y.index]].mean(); tw = welch(n[w], n[~w])
    ok = d > 0 and tw >= 2 and d10 >= d / 2 and npos >= 6; v = "✅ 支持" if ok else ("❌ 證偽" if d <= 0 else "未能判斷")
    cash = tb.reindex(n.index, method="ffill"); sx = (n - cash)[~w]; sx10 = sx[sx.index >= "2016-11-01"]; use = ok and sx.mean() <= 0 and sx10.mean() <= 0
    o = P[P.index < "2003-05-01"]; wo = pd.Series(o.index.month.isin((11, 12, 1, 2, 3, 4)), index=o.index)
    out += [f"| **面板等權** | {pc(o[wo].mean() - o[~wo].mean())}（t {welch(o[wo], o[~wo]):+.2f}） | {pc(n[w].mean())} | {pc(n[~w].mean())} | {pc(d)}（t {tw:+.2f}） | {pc(d10)}（t {welch(y[w[y.index]], y[~w[y.index]]):+.2f}） |", "", f"- 各自為正 {npos}／8；判決：**{v}**",
            f"- 夏半年面板每月回報 − 國庫券利率：樣本外 {pc(sx.mean())}、最近 10 年 {pc(sx10.mean())} → **{'✅ 有用（夏天唔揸冇損失）' if use else '❌ 唔合格（夏天照樣賺，唔揸有損失，或者主檢驗未過）'}**",
            "- 樣本外面板逐月平均：" + "、".join(f"{k} 月 {pc(x.mean())}" for k, x in n.groupby(n.index.month)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
