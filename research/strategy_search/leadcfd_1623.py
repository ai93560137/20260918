"""[IDEAS #1623] 假設 H38：美國收市方向（VIX 變動、標普回報）→ 日經／澳洲 200／英國 100 CFD 本地日間時段。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/leadcfd_1623.py → LEADCFD_1623.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_1598 as B0   # noqa: E402
import localfix_1587 as LF  # noqa: E402
import premia_1453 as PM    # noqa: E402

OUT = os.path.join(HERE, "LEADCFD_1623.md")
COST = 0.0002
TGT = {"日經 CFD（東京 09–15 點）": ("JPNIDXJPY", "Asia/Tokyo", tuple(range(9, 15))), "澳洲 200 CFD（悉尼 10–16 點）": ("AUSIDXAUD", "Australia/Sydney", tuple(range(10, 16))),
       "英國 100 CFD（倫敦 08–16 點）": ("GBRIDXGBP", "Europe/London", tuple(range(8, 16)))}


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 100 and x.std() > 0 else float("nan")


def main():
    vix = B0.fred("VIXCLS").diff().dropna(); spx = PM.series("^GSPC").pct_change().dropna(); SIG = {"VIX 跌做多": -vix, "標普升做多": spx}
    out = ["# #1623：假設 H38 美國收市方向 → 亞洲／歐洲股指 CFD 日間時段", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；訊號＝嚴格早過本地交易日嘅最後一個美國交易日；每次來回成本 {100 * COST:.2f}%；單位 %；只讀研究", "",
           "| 目標 | 訊號 | 期間 | 日數 | 每日（t） | 前半／後半 | 扣成本（t） | 最近 5 年扣成本（t） | 支持 | 賺錢 |", "|---|---|---|---|---|---|---|---|---|---|"]
    nm = 0
    for tn, (sym, tz, hrs) in TGT.items():
        try:
            w = LF.win(sym, tz, hrs)
        except Exception as exc:  # noqa: BLE001
            out.append(f"| {tn} | — | 冇數據：{str(exc)[:60]} | | | | | | | |"); continue
        w = w[w.abs() < 0.15]
        for sn, s in SIG.items():
            k = s.index.searchsorted(w.index, side="left") - 1; ok = k >= 0; sg = pd.Series(np.sign(s.values[k[ok]]), index=w.index[ok]); x = (sg * w[w.index[ok]])[sg != 0].dropna(); h = len(x) // 2; n = x - COST; n5 = n[n.index >= "2021-11-01"]
            sup = x.mean() > 0 and ts(x) >= 3 and x.iloc[:h].mean() > 0 and x.iloc[h:].mean() > 0; mon = sup and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0; nm += mon
            out.append(f"| {tn} | {sn} | {x.index[0]:%Y-%m}–{x.index[-1]:%Y-%m} | {len(x)} | {100 * x.mean():+.3f}（{ts(x):+.2f}） | {100 * x.iloc[:h].mean():+.3f}／{100 * x.iloc[h:].mean():+.3f} | {100 * n.mean():+.3f}（{ts(n):+.2f}） | {100 * n5.mean():+.3f}（{ts(n5):+.2f}） | {'✅' if sup else '❌'} | {'✅' if mon else '❌'} |")
    out += ["", f"- 賺錢嘅格數：{nm}／6 → **{'有發現（只出影子提案）' if nm >= 1 else '冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
