"""[IDEAS #11024] 假設 R25：美股 pre-FOMC 漂移（議息日收市對收市）發表後樣本外。規格同門檻以 IDEAS 預先登記為準（11-17 00:25 UTC），只測一次。
用法：python3 research/strategy_search/usfomc_11024.py → USFOMC_11024.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lunar_11020 as LN  # noqa: E402  daily()

OUT = os.path.join(HERE, "USFOMC_11024.md")
DATES = os.path.join(HERE, "..", "macro_data", "fomc_dates_1994.csv")
MK = {"標普 500": "^GSPC", "納指 100": "^NDX", "DAX": "^GDAXI", "富時": "^FTSE"}
PUB = "2011-09-01"
COST = 0.0002


def welch(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 3 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    F = pd.DatetimeIndex(pd.to_datetime(pd.read_csv(DATES).date))
    out = ["# #11024：假設 R25 美股 pre-FOMC 漂移（議息日收市對收市）發表後樣本外", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；定期 FOMC {len(F)} 次（1994–2026）；發表前＝–2011-08、發表後＝2011-09 起；只讀研究，只測一次", "",
           "| 市場 | 段 | 議息日平均（次數） | 其他日平均 | 差 | Welch t |", "|---|---|---|---|---|---|"]
    res = {}
    for n, tk in MK.items():
        r = LN.daily(tk); r = r[(r.index >= "1994-01-01") & (r.index <= "2026-10-31")]; isF = r.index.isin(F)
        for lab, m in (("發表前", r.index < PUB), ("發表後", r.index >= PUB), ("最近 3 年", r.index >= "2023-11-01"), ("最近 12 個月", r.index >= "2025-11-01")):
            a, b = r[m & isF], r[m & ~isF]; res[(n, lab)] = (a, b)
            out.append(f"| {n} | {lab} | {pc(a.mean())}（{len(a)}） | {pc(b.mean())} | {pc(a.mean() - b.mean())} | {welch(a, b) if len(a) > 3 else float('nan'):+.2f} |")
    pre, post = res[("標普 500", "發表前")], res[("標普 500", "發表後")]
    dpre, dpost = pre[0].mean() - pre[1].mean(), post[0].mean() - post[1].mean()
    c1 = dpost > 0 and welch(*post) >= 2.0; c2 = dpost >= 0.8 * dpre
    c3 = all(res[(n, "發表後")][0].mean() - res[(n, "發表後")][1].mean() > 0 for n in MK if n != "標普 500")
    l3, l12 = res[("標普 500", "最近 3 年")][0] - COST, res[("標普 500", "最近 12 個月")][0] - COST
    c4 = l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4
    out += ["", f"- (1) 發表後標普差 > 0、t ≥ 2.0：{'✓' if c1 else '✗'}；(2) 發表後 ≥ 發表前 0.8 倍：{'✓' if c2 else '✗'}（{pc(dpost)} 對 {pc(dpre)}）；(3) 其他三個市場發表後正：{'✓' if c3 else '✗'}；(4) 交易版最近 3 年 {pc(l3.sum())}、12 個月 {pc(l12.sum())}：{'✓' if c4 else '✗'}",
            "- 標普議息日按年平均：" + "、".join(f"{y} {pc(g.mean())}" for y, g in res[('標普 500', '發表後')][0].groupby(res[('標普 500', '發表後')][0].index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
