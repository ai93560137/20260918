"""[IDEAS #11012] 假設 R13：FOMC 週期偶數週（Cieslak–Morse–Vissing-Jorgensen 2019）發表後樣本外。
規格同門檻以 IDEAS 預先登記為準（11-16 22:30 UTC），只測一次。
週定義照登記：k＝距離之前議息日嘅美國交易日數；議息前一日 k＝−1 歸入新週期；週＝floor((k+1)/5)；只用第 0–7 週，偶數＝0、2、4、6。
只報：CMV 原文「議息前第 2–6 日＝第 −1 週（奇數）」嘅版本。
用法：python3 research/strategy_search/fomccycle_11012.py → FOMCCYCLE_11012.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402

OUT = os.path.join(HERE, "FOMCCYCLE_11012.md")
DATES = os.path.join(HERE, "..", "macro_data", "fomc_dates_1994.csv")
MK = {"標普 500": "^GSPC", "DAX": "^GDAXI", "富時": "^FTSE", "日經": "^N225", "恒指": "^HSI"}
COST = 0.0002


def daily(tk):
    t, c = DR.load(tk)
    s = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize()); s = s[~s.index.duplicated()].sort_index()
    r = s.pct_change(); return r[(r.abs() < 0.25)].dropna()


def cycle_weeks(days, F):
    idx = pd.DatetimeIndex(days); pos = idx.searchsorted(F)       # 議息日（或之後第一個交易日）嘅位置
    pos = np.unique(pos[pos < len(idx)])
    reg, cmv = np.full(len(idx), np.nan), np.full(len(idx), np.nan)
    for i in range(len(idx)):
        j_next = pos[pos >= i]; j_prev = pos[pos <= i]
        dn = (j_next[0] - i) if len(j_next) else 999
        if dn == 1:
            k = -1
        elif len(j_prev):
            k = i - j_prev[-1]
        else:
            continue
        w = (k + 1) // 5
        if 0 <= w <= 7:
            reg[i] = w
        cmv[i] = -1 if 2 <= dn <= 6 else w
    return pd.Series(reg, index=idx), pd.Series(cmv, index=idx)


def welch(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    F = pd.to_datetime(pd.read_csv(DATES).date)
    us = daily("^GSPC"); us = us[(us.index >= "1994-01-01") & (us.index <= "2026-10-31")]
    WK, CMV = cycle_weeks(us.index, F)
    out = ["# #11012：假設 R13 FOMC 週期偶數週（CMV 2019）發表後樣本外", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；定期 FOMC {len(F)} 次（1994–2026）；週期用美國交易日計，其他市場按同一曆日對應；單位：點子（每日）；只讀研究，只測一次", "",
           "| 市場 | 段 | 偶數週日均 | 奇數週日均 | 差 | Welch t |", "|---|---|---|---|---|---|"]
    res = {}
    for n, tk in MK.items():
        r = us if tk == "^GSPC" else daily(tk)
        wk = WK.reindex(r.index, method="ffill", tolerance=pd.Timedelta(days=3))
        for lab, lo, hi in (("發表前 1994–2016", "1994-01-01", "2016-12-31"), ("發表後 2017–2026", "2017-01-01", "2026-10-31"), ("最近 3 年", "2023-11-01", "2026-10-31"), ("最近 12 個月", "2025-11-01", "2026-10-31")):
            m = (r.index >= lo) & (r.index <= hi) & wk.notna().values
            ev, od = r[m & (wk % 2 == 0).values], r[m & (wk % 2 == 1).values]
            d = ev.mean() - od.mean(); res[(n, lab)] = (d, welch(ev, od), ev, od)
            out.append(f"| {n} | {lab} | {bp(ev.mean())}（{len(ev)}） | {bp(od.mean())}（{len(od)}） | {bp(d)} | {welch(ev, od):+.2f} |")
    pre, post = res[("標普 500", "發表前 1994–2016")], res[("標普 500", "發表後 2017–2026")]
    c1 = post[0] > 0 and post[1] >= 2.0; c2 = post[0] >= 0.8 * pre[0]
    c3 = sum(res[(n, "發表後 2017–2026")][0] > 0 for n in MK if n != "標普 500") >= 3
    # 交易版：只喺偶數週持有標普
    ev_mask = (WK % 2 == 0)
    hold = ev_mask.astype(float); sw = hold.diff().abs().fillna(0)
    strat = us * hold - COST * sw
    l3, l12 = strat[strat.index >= "2023-11-01"], strat[strat.index >= "2025-11-01"]
    c4 = l3.sum() > 0 and l12.sum() > 0 and res[("標普 500", "最近 3 年")][0] > 0 and res[("標普 500", "最近 12 個月")][0] > 0
    ok = c1 and c2 and c3 and c4
    # 只報：CMV 第 −1 週版本
    m = (us.index >= "2017-01-01") & CMV.notna().values
    ev2, od2 = us[m & (CMV % 2 == 0).values], us[m & (CMV % 2 != 0).values]
    out += ["", f"- (1) 發表後標普差 > 0、t ≥ 2.0：{'✓' if c1 else '✗'}；(2) 發表後 ≥ 發表前 0.8 倍：{'✓' if c2 else '✗'}（{bp(post[0])} 對 {bp(pre[0])}）；(3) 其他四個市場發表後 ≥ 3 個正：{'✓' if c3 else '✗'}；(4) 交易版最近 3 年 {bp(l3.sum())}、12 個月 {bp(l12.sum())}，兩段差距都正：{'✓' if c4 else '✗'}",
            f"- 只報（CMV 原文第 −1 週定義）發表後標普：偶數 {bp(ev2.mean())}、其他 {bp(od2.mean())}，差 {bp(ev2.mean() - od2.mean())}（Welch {welch(ev2, od2):+.2f}）", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
