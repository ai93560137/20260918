"""[IDEAS #1633] 假設 H48：歐元倫敦 11–13 點走弱喺 TARGET 假期（歐洲央行冇定盤）有冇。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/eurtarget_1633.py → EURTARGET_1633.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd
from dateutil.easter import easter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "EURTARGET_1633.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def target_days(y0, y1):
    out = []
    for y in range(y0, y1 + 1):
        e = easter(y); out += [e - dt.timedelta(days=2), e + dt.timedelta(days=1), dt.date(y, 5, 1), dt.date(y, 12, 26), dt.date(y, 12, 25), dt.date(y, 1, 1)]
    return pd.DatetimeIndex(out)


def uk_only(y0, y1):
    out = []
    for y in range(y0, y1 + 1):
        may = pd.date_range(f"{y}-05-01", f"{y}-05-31", freq="W-MON"); aug = pd.date_range(f"{y}-08-01", f"{y}-08-31", freq="W-MON"); out += [may[0], may[-1], aug[-1]]
    return pd.DatetimeIndex(out)


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    w = -FX.window("EURUSD_ALL", (11, 12)); T = target_days(2003, 2026); U = uk_only(2003, 2026).difference(T); it = w.index.isin(T); iu = w.index.isin(U); a, b, u = w[it], w[~it & ~iu], w[iu]; tw = welch(a, b)
    v = "支持定盤機制（冇定盤嘅日子冇咗）" if (a.mean() <= b.mean() / 2 and tw <= -1.64) else ("唔支持（冇定盤都照有）" if a.mean() >= 0.75 * b.mean() else "未能判斷")
    out = ["# #1633：假設 H48 歐元倫敦 11–13 點走弱——歐洲央行冇定盤嘅日子有冇", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy EURUSD 每小時買入價 2003-05–2026-10；做空 EURUSD 11–13 點；單位：點子；只讀研究", "",
           "| 日子 | 日數 | 每日平均（t） | 標準差 |", "|---|---|---|---|", f"| 正常日 | {len(b)} | {bp(b.mean())}（{ts(b):+.2f}） | {1e4 * b.std():.1f} |", f"| TARGET 假期（歐洲央行冇定盤） | {len(a)} | {bp(a.mean())}（{ts(a):+.2f}） | {1e4 * a.std():.1f} |",
           f"| 只有英國放假（歐洲央行照定盤；對照） | {len(u)} | {bp(u.mean())}（{ts(u):+.2f}） | {1e4 * u.std():.1f} |", "", f"- TARGET 假期 − 正常日 Welch t {tw:+.2f}；判決：**{v}**",
           "- TARGET 假期逐類：" + "、".join(f"{lab} {bp(w[w.index.isin(pd.DatetimeIndex(ds))].mean())}（{int(w.index.isin(pd.DatetimeIndex(ds)).sum())} 日）" for lab, ds in (("耶穌受難日", [easter(y) - dt.timedelta(days=2) for y in range(2003, 2027)]), ("復活節星期一", [easter(y) + dt.timedelta(days=1) for y in range(2003, 2027)]), ("5 月 1 日", [dt.date(y, 5, 1) for y in range(2003, 2027)]), ("12 月 26 日", [dt.date(y, 12, 26) for y in range(2003, 2027)]))), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
