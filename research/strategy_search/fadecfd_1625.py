"""[IDEAS #1625] 假設 H40：亞洲股指 CFD 本地日間時段回吐美股帶動嘅隔夜方向（反向），用未睇過嘅香港／中國 A50／新加坡驗證。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/fadecfd_1625.py → FADECFD_1625.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import localfix_1587 as LF  # noqa: E402
import premia_1453 as PM    # noqa: E402

OUT = os.path.join(HERE, "FADECFD_1625.md")
COST = 0.0003
NEW = {"香港指數 CFD（10–16 點）": ("HKGIDXHKD", "Asia/Hong_Kong", tuple(range(10, 16))), "中國 A50 CFD（上海 10–15 點）": ("CHIIDXUSD", "Asia/Shanghai", tuple(range(10, 15))), "新加坡指數 CFD（09–17 點）": ("SGDIDXSGD", "Asia/Singapore", tuple(range(9, 17)))}
SEEN = {"日經 CFD（已睇過，對照）": ("JPNIDXJPY", "Asia/Tokyo", tuple(range(9, 15))), "澳洲 200 CFD（已睇過，對照）": ("AUSIDXAUD", "Australia/Sydney", tuple(range(10, 16)))}


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 100 and x.std() > 0 else float("nan")


def leg(sym, tz, hrs, spx):
    w = LF.win(sym, tz, hrs); w = w[w.abs() < 0.15]; k = spx.index.searchsorted(w.index, side="left") - 1; ok = k >= 0; sg = pd.Series(np.sign(spx.values[k[ok]]), index=w.index[ok]); x = (-sg * w[w.index[ok]])[sg != 0].dropna(); return x


def main():
    spx = PM.series("^GSPC").pct_change().dropna(); out = ["# #1625：假設 H40 亞洲股指 CFD 日間回吐美股帶動嘅隔夜方向（反向策略）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；標普升 → 本地日間做空、跌 → 做多；成本 {100 * COST:.2f}%／次；單位 %；只讀研究", "",
           "| 市場 | 期間 | 日數 | 每日（t） | 前半／後半 | 扣成本（t） | 最近 5 年扣成本（t） |", "|---|---|---|---|---|---|---|"]
    X = {}
    for grp in (NEW, SEEN):
        for nm, (sym, tz, hrs) in grp.items():
            try:
                x = leg(sym, tz, hrs, spx)
            except Exception as exc:  # noqa: BLE001
                out.append(f"| {nm} | 冇數據：{str(exc)[:50]} | | | | | |"); continue
            if grp is NEW:
                X[nm] = x
            h = len(x) // 2; n = x - COST; n5 = n[n.index >= "2021-11-01"]
            out.append(f"| {nm} | {x.index[0]:%Y-%m}–{x.index[-1]:%Y-%m} | {len(x)} | {100 * x.mean():+.3f}（{ts(x):+.2f}） | {100 * x.iloc[:h].mean():+.3f}／{100 * x.iloc[h:].mean():+.3f} | {100 * n.mean():+.3f}（{ts(n):+.2f}） | {100 * n5.mean():+.3f}（{ts(n5):+.2f}） |")
    if len(X) == 3:
        P = pd.DataFrame(X).mean(axis=1).dropna(); h = len(P) // 2; n = P - COST; n5 = n[n.index >= "2021-11-01"]; each = all(x.mean() > 0 for x in X.values())
        sup = P.mean() > 0 and ts(P) >= 3 and P.iloc[:h].mean() > 0 and P.iloc[h:].mean() > 0 and each; v = "✅ 支持" if sup else ("❌ 證偽" if P.mean() <= 0 else "未能判斷"); mon = sup and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0
        out += [f"| **三個未睇過市場等權** | {P.index[0]:%Y-%m}–{P.index[-1]:%Y-%m} | {len(P)} | {100 * P.mean():+.3f}（{ts(P):+.2f}） | {100 * P.iloc[:h].mean():+.3f}／{100 * P.iloc[h:].mean():+.3f} | {100 * n.mean():+.3f}（{ts(n):+.2f}） | {100 * n5.mean():+.3f}（{ts(n5):+.2f}） |", "", f"- 判決：**{v}**；賺錢：**{'✅ 合格（只出影子提案）' if mon else '❌ 唔合格'}**", ""]
    else:
        out += ["", "- 判唔到：三個未睇過市場嘅數據唔齊", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
