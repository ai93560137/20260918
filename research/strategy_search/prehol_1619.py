"""[IDEAS #1619] 假設 H34：假期前一日股指偏升，1990 之後樣本外，八個指數。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/prehol_1619.py → PREHOL_1619.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "PREHOL_1619.md")
IDX = ["^GSPC", "^NDX", "^GDAXI", "^FTSE", "^FCHI", "^N225", "^AXJO", "^GSPTSE"]
COST = 0.0002


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def split(tk):
    r = PM.series(tk).pct_change().dropna(); r = r[(r.index <= "2026-10-31") & (r.index.dayofweek < 5)]; d = r.index; nxt = pd.Series(d[1:], index=d[:-1])
    nb = pd.Series([np.busday_count(a.date(), b.date()) for a, b in nxt.items()], index=nxt.index)       # 下一個交易日相隔幾多個平日；> 1＝中間有假期
    pre = nb.reindex(r.index).fillna(1) > 1; return r, pre


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1619：假設 H34 假期前一日股指偏升（1990 之後樣本外）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 指數日線；假期前一日＝下一個交易日之前有平日冇開市；只讀研究", "",
           "| 指數 | 1990–2026 次數 | 假期前一日（t） | 其他日子 | 差（Welch t） | 最近 10 年差 | 2021-11 起扣成本 |", "|---|---|---|---|---|---|---|"]
    A, B, A10, B10, N, npos = [], [], [], [], [], 0
    for tk in IDX:
        r, pre = split(tk); x = r[r.index >= "1990-01-01"]; p = pre[x.index]; a, b = x[p], x[~p]; y = x[x.index >= "2016-11-01"]; py = pre[y.index]; d = a.mean() - b.mean(); npos += d > 0
        n = a - COST; A.append(a); B.append(b); A10.append(y[py]); B10.append(y[~py]); N.append(n)
        out.append(f"| {tk} | {len(a)} | {pc(a.mean())}（t {ts(a):+.2f}） | {pc(b.mean())} | {pc(d)}（t {welch(a, b):+.2f}） | {pc(y[py].mean() - y[~py].mean())} | {pc(n[n.index >= '2021-11-01'].mean())} |")
    a, b, a10, b10, n = pd.concat(A), pd.concat(B), pd.concat(A10), pd.concat(B10), pd.concat(N).sort_index(); d = a.mean() - b.mean(); d10 = a10.mean() - b10.mean(); tw = welch(a, b)
    ok = d > 0 and tw >= 2.5 and d10 >= d / 2 and npos >= 6; v = "✅ 支持" if ok else ("❌ 證偽" if d <= 0 else "未能判斷"); n5 = n[n.index >= "2021-11-01"]
    out += [f"| **面板合併** | {len(a)} | {pc(a.mean())}（t {ts(a):+.2f}） | {pc(b.mean())} | {pc(d)}（t {tw:+.2f}） | {pc(d10)}（t {welch(a10, b10):+.2f}） | {pc(n5.mean())}（t {ts(n5):+.2f}） |", "", f"- 各自為正 {npos}／8；判決：**{v}**",
            f"- 賺錢（扣 0.02%）：每次 {pc(n.mean())}（t {ts(n):+.2f}；合併 t 值未處理同日相關，偏高）；最近 5 年 {pc(n5.mean())}（t {ts(n5):+.2f}） → **{'✅ 合格' if (ok and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0) else '❌ 唔合格'}**"]
    r, pre = split("^GSPC"); x = r[(r.index >= "1970-01-01") & (r.index < "1990-01-01")]; p = pre[x.index]
    out += [f"- 重現對照（標普 1970–1989）：假期前一日 {pc(x[p].mean())}（{int(p.sum())} 次）、其他日子 {pc(x[~p].mean())}、差 Welch t {welch(x[p], x[~p]):+.2f}", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
