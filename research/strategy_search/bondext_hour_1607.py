"""[IDEAS #1607] 月尾最後 3 個交易日美國長債 CFD 逐個鐘回報（描述性）。用法：python3 research/strategy_search/bondext_hour_1607.py → BONDEXT_HOUR_1607.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "BONDEXT_HOUR_1607.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.1f}"  # noqa: E731
    s, _ = FX.load("USTBONDTRUSD"); loc = s.index.tz_convert("America/New_York"); df = pd.DataFrame({"r": s.values, "h": loc.hour, "d": loc.normalize().tz_localize(None)}); df = df[(df.d.dt.dayofweek < 5) & (df.d <= "2026-10-31") & (~df.d.dt.month.isin((2, 5, 8, 11)))]          # CFD 喺 2、5、8、11 月尾換月有跳價，剔除
    piv = df.pivot_table(index="d", columns="h", values="r", aggfunc="sum"); day = piv[[h for h in range(8, 17) if h in piv]].dropna(); full = df.groupby("d").r.sum().reindex(day.index)
    m = pd.Series(day.index.to_period("M"), index=day.index); rk = m.groupby(m).cumcount(ascending=False); out = ["# #1607：月尾最後 3 個交易日美國長債 CFD 逐個鐘回報（描述性）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy USTBOND 每小時買入價 {day.index[0]:%Y-%m}–{day.index[-1]:%Y-%m}；紐約時間；剔除 2、5、8、11 月（CFD 換月跳價）；單位：點子（0.01%）；樣本細，只供參考", "",
        "| 日子 | 日數 | " + " | ".join(f"{h}–{h + 1}" for h in day.columns) + " | 08–17 合計（t） | 全日（t） |", "|---|---|" + "---|" * (len(day.columns) + 2)]
    for lab, sel in (("月尾日", rk == 0), ("倒數第 2 日", rk == 1), ("倒數第 3 日", rk == 2), ("其他日子", rk > 2)):
        x = day[sel]; tot = x.sum(axis=1); f = full[sel]
        out.append(f"| {lab} | {len(x)} | " + " | ".join(bp(x[h].mean()) for h in day.columns) + f" | {bp(tot.mean())}（{ts(tot):+.1f}） | {bp(f.mean())}（{ts(f):+.1f}） |")
    x = day[rk == 0]; aft = x[[h for h in (12, 13, 14, 15) if h in x]].sum(axis=1); f = full[rk == 0]
    out += ["", f"- 月尾日 12–16 點：{bp(aft.mean())} 點子（t {ts(aft):+.2f}）；全日 {bp(f.mean())} 點子（t {ts(f):+.2f}）；最後 3 日全日合計平均 {bp(full[rk <= 2].groupby(m[rk <= 2]).sum().mean())} 點子", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
