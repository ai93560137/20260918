"""[IDEAS #1719] 假設 H132：日經期權結算週（SQ 週）「魔之星期三」。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/sqweek_1719.py → SQWEEK_1719.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM   # noqa: E402

OUT = os.path.join(HERE, "SQWEEK_1719.md"); COST = 0.0002


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    r = PM.series("^N225").pct_change().dropna(); r = r[(r.index >= "2000-01-01") & (r.index <= "2026-10-31")]
    sq = []
    for p in pd.period_range("2000-01", "2026-10", freq="M"):
        d = p.to_timestamp(); d += pd.Timedelta(days=(4 - d.dayofweek) % 7 + 7); sq.append(d)
    sq = pd.DatetimeIndex(sq); wed, thu = sq - pd.Timedelta(days=2), sq - pd.Timedelta(days=1)
    ev = r[r.index.isin(wed)]; oth = r[(r.index.dayofweek == 2) & ~r.index.isin(wed)]; a, b = ev[ev.index < "2013-01-01"], ev[ev.index >= "2013-01-01"]; ex = ev - oth.mean()
    net = -ev - COST; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    ok = ev.mean() < 0 and ts(ev) <= -3 and a.mean() < 0 and b.mean() < 0 and abs(b.mean()) >= 0.75 * abs(a.mean()) and ts(ex) <= -2.5 and l3.sum() > 0 and l12.sum() > 0
    out = ["# #1719：假設 H132 日經 SQ 週「魔之星期三」", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；日經收市→收市；2000-01–2026-10；只讀研究", "",
           "| 日子 | 全期（t，次數） | 2000–2012 | 2013–2026 |", "|---|---|---|---|",
           f"| **SQ 週星期三（主）** | {pc(ev.mean())}（{ts(ev):+.2f}，{len(ev)}） | {pc(a.mean())}（{ts(a):+.2f}） | {pc(b.mean())}（{ts(b):+.2f}） |",
           f"| 其他星期三 | {pc(oth.mean())}（{ts(oth):+.2f}，{len(oth)}） | | |"]
    for lab, idx in (("SQ 週星期四（只報）", thu), ("SQ 當日（只報）", sq)):
        x = r[r.index.isin(idx)]; out.append(f"| {lab} | {pc(x.mean())}（{ts(x):+.2f}，{len(x)}） | {pc(x[x.index < '2013-01-01'].mean())} | {pc(x[x.index >= '2013-01-01'].mean())} |")
    out += ["", f"- 減其他星期三平均：{pc(ex.mean())}（t {ts(ex):+.2f}）；做空扣成本：最近 3 年合計 {pc(l3.sum())}、最近 12 個月 {pc(l12.sum())}", f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
