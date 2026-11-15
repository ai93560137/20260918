"""[IDEAS #1621] 假設 H36：黃金期貨換月／期權到期前（1、3、5、7、9、11 月尾前）現貨黃金偏弱。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/goldroll_1621.py → GOLDROLL_1621.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "GOLDROLL_1621.md")
ROLL = (1, 3, 5, 7, 9, 11)


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    s = SC.load("XAUUSD"); ny = s.index.tz_convert("America/New_York"); d = (ny + pd.Timedelta(hours=7)).normalize().tz_localize(None)      # 17:00 之後算下一日
    r = pd.Series(s.values, index=d).groupby(level=0).sum(); r = r[(r.index.dayofweek < 5) & (r.index <= "2026-10-31")]
    m = pd.Series(r.index.to_period("M"), index=r.index); back = m.groupby(m).cumcount(ascending=False); i = (back >= 1) & (back <= 4); w = r[i].groupby(m[i]).sum(); cnt = r.groupby(m).count(); w = w[cnt.reindex(w.index) >= 15]
    a, b = w[w.index.month.isin(ROLL)], w[~w.index.month.isin(ROLL)]; a1, a2 = a[a.index < "2016-01"], a[a.index >= "2016-01"]; tw = welch(a, b)
    ok = a.mean() < 0 and ts(a) <= -2 and tw <= -2 and a1.mean() < 0 and a2.mean() < 0; v = "✅ 支持" if ok else ("❌ 證偽" if a.mean() >= 0 else "未能判斷"); n = -a - 0.0003; n5 = n[n.index >= "2021-11"]
    out = ["# #1621：假設 H36 黃金期貨換月／期權到期前偏弱", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy XAUUSD 每小時合成日線（紐約 17:00 收市）{r.index[0]:%Y-%m}–{r.index[-1]:%Y-%m}；窗口＝倒數第 6 日收市 → 倒數第 2 日收市；只讀研究", "",
           "| 月份 | 個數 | 窗口 4 日回報（t） | 2016 之前 | 2016 之後 |", "|---|---|---|---|---|",
           f"| 換月月份（1、3、5、7、9、11 月） | {len(a)} | {pc(a.mean())}（t {ts(a):+.2f}） | {pc(a1.mean())} | {pc(a2.mean())} |", f"| 其他月份 | {len(b)} | {pc(b.mean())}（t {ts(b):+.2f}） | {pc(b[b.index < '2016-01'].mean())} | {pc(b[b.index >= '2016-01'].mean())} |", "",
           f"- 換月月份 − 其他月份 Welch t {tw:+.2f}；判決：**{v}**", f"- 換月月份窗口做空扣 0.03%：每次 {pc(n.mean())}（t {ts(n):+.2f}）；最近 5 年 {pc(n5.mean())} → **{'✅ 合格' if (ok and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0) else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
