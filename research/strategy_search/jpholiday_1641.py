"""[IDEAS #1641] 假設 H54：日本休市日，境外日經（CFD）偏升。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/jpholiday_1641.py → JPHOLIDAY_1641.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "JPHOLIDAY_1641.md")
COST = 0.0003


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def daily(sym):
    s, _ = FX.load(sym); tk = s.index.tz_convert("Asia/Tokyo"); d = (tk - pd.Timedelta(hours=8)).normalize().tz_localize(None); r = pd.Series(s.values, index=d).groupby(level=0).sum(); return r[(r.index.dayofweek < 5) & (r.abs() < 0.15) & (r.index <= "2026-10-31")]


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    nk = PM.series("^N225"); r = daily("JPNIDXJPY"); r = r[r.index >= "2012-02-01"]; c = pd.Series(~r.index.isin(nk.index), index=r.index); ro = c.shift(1).fillna(False) & ~c; a, b = r[c], r[~c]; a1, a2 = a[a.index < "2019-01-01"], a[a.index >= "2019-01-01"]; tw = welch(a, b)
    sup = a.mean() > 0 and tw >= 2 and a1.mean() > 0 and a2.mean() > 0; v = "✅ 支持" if sup else ("❌ 證偽" if a.mean() <= 0 else "未能判斷"); n = a - COST; n5 = n[n.index >= "2021-11-01"]; mon = sup and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0
    run = c.groupby((c != c.shift()).cumsum()).transform("size"); single, multi = r[c & (run == 1)], r[c & (run > 1)]; u = daily("USDJPY").reindex(r.index); ua = u[c].dropna()
    out = ["# #1641：假設 H54 日本休市日，境外日經（CFD）偏升", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy JPN.IDX 每小時買入價合成日回報（東京 08:00 → 翌日 08:00）{r.index[0]:%Y-%m}–{r.index[-1]:%Y-%m}；休市日＝^N225 冇開市嘅平日；只讀研究", "",
           "| | 日數 | 平均（t） | 為正 |", "|---|---|---|---|", f"| 日本休市日 | {len(a)} | {pc(a.mean())}（{ts(a):+.2f}） | {100 * (a > 0).mean():.0f}% |", f"| 其他日子 | {len(b)} | {pc(b.mean())}（{ts(b):+.2f}） | {100 * (b > 0).mean():.0f}% |",
           f"| 休市日：2012–2018 ／ 2019–2026 | {len(a1)}／{len(a2)} | {pc(a1.mean())}／{pc(a2.mean())} | |", f"| 重開第一日 | {int(ro.sum())} | {pc(r[ro].mean())}（{ts(r[ro]):+.2f}） | |", f"| 單日假期 ／ 連續假期 | {len(single)}／{len(multi)} | {pc(single.mean())}（{ts(single):+.2f}）／{pc(multi.mean())}（{ts(multi):+.2f}） | |",
           f"| USDJPY 喺日本休市日（描述） | {len(ua)} | {pc(ua.mean())}（{ts(ua):+.2f}） | |", "", f"- 休市日 − 其他日子 Welch t {tw:+.2f}；判決：**{v}**；扣 0.03%：{pc(n.mean())}（t {ts(n):+.2f}），最近 5 年 {pc(n5.mean())} → **{'✅ 合格' if mon else '❌ 唔合格'}**",
           "- 逐年休市日平均：" + "、".join(f"{y} {100 * x.mean():+.2f}%〔{len(x)}〕" for y, x in a.groupby(a.index.year)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
