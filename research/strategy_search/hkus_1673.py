"""[IDEAS #1673] 假設 H86：內地休市日港股偏強——係咪只係跟外圍（美股）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hkus_1673.py → HKUS_1673.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as C   # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "HKUS_1673.md")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    df = C.frame("^HSI"); sp = PM.series("^GSPC").pct_change().dropna(); k = sp.index.searchsorted(df.index, side="left") - 1; df["us"] = np.where(k >= 0, sp.values[np.clip(k, 0, None)], np.nan); df = df.dropna()
    cols = ["c", "tom", "preh", "w0", "w1", "w2", "w3", "us"]; X = np.column_stack([np.ones(len(df))] + [df[c].values for c in cols]); b, t = C.nw(X, df.r.values); c = df.c == 1
    a, o = df.us[c], df.us[~c]; w = float((a.mean() - o.mean()) / np.sqrt(a.var(ddof=1) / len(a) + o.var(ddof=1) / len(o)))
    out = ["# #1673：假設 H86 內地休市日港股偏強——係咪只係跟外圍（美股）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線 2000-01–2026-10；喺 #1661 迴歸加「前一個美國交易日標普回報」；Newey-West（5 期）t；只讀研究", "",
           "| 變數 | 系數 | t |", "|---|---|---|", f"| **內地休市日** | **{pc(b[1])}** | **{t[1]:+.2f}** |", f"| 月頭窗口 | {pc(b[2])} | {t[2]:+.2f} |", f"| 香港假期前一日 | {pc(b[3])} | {t[3]:+.2f} |", f"| 前一晚標普回報（每 1%） | {b[8]:+.3f} | {t[8]:+.2f} |", "",
           f"- 休市日前一晚標普平均 {pc(a.mean())}（t {C.ts(a):+.2f}，{len(a)} 日）；其他日子 {pc(o.mean())}；差距 Welch t {w:+.2f}"]
    sh = PM.series("000001.SS")
    for n, tk in (("日經 225", "^N225"), ("海峽時報", "^STI"), ("標普 500（同一日曆日）", "^GSPC")):
        r = PM.series(tk).pct_change().dropna(); r = r[(r.index >= "2000-01-01") & (r.index <= "2026-10-31") & (r.index.dayofweek < 5)]; cc = ~r.index.isin(sh.index); x, y = r[cc], r[~cc]
        out.append(f"- {n}：內地休市日 {pc(x.mean())}（t {C.ts(x):+.2f}，{len(x)} 日）；其他日子 {pc(y.mean())}")
    v = "✅ 穩健" if (b[1] >= 0.002 and t[1] >= 2.5) else ("❌ 被外圍解釋" if (b[1] < 0.0015 or t[1] < 2) else "介乎兩者之間")
    out += ["", f"## 判決：**{v}**（休市日系數 {pc(b[1])}，t {t[1]:+.2f}）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
