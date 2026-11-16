"""[IDEAS #1730] 假設 H142：港股最後五分鐘＋收市競價升幅嘅來源（被動資金定係報價假象）。規格同門檻以 IDEAS 預先登記為準（11-16 UTC）。
用法：HK_K1M_DIR=<快取> python3 research/strategy_search/hkclosemech_1730.py → HKCLOSEMECH_1730.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402
import hksolo_1723 as HS     # noqa: E402

OUT = os.path.join(HERE, "HKCLOSEMECH_1730.md")


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    H, E = HS.load("HSI"), HS.load("2800"); H = H[(H.index >= "2018-11-12") & (H.index <= "2026-10-31")]; sh = HR.yahoo_ohlcv("000001.SS"); H = H[H.index.isin(sh.index)].dropna(subset=["15:55", "16:00"]); E = E.reindex(H.index)
    y = H["16:00"] / H["15:55"] - 1; ye = E["16:00"] / E["15:55"] - 1; day = H["15:55"] / H["09:30"] - 1
    per = H.index.to_period("M"); last = pd.Series(H.index, index=H.index).groupby(per).transform("max") == H.index; me = pd.Series(last.values, index=H.index); msci = me & H.index.month.isin([2, 5, 8, 11])
    t1, t2 = welch(y[me], y[~me]), welch(y[msci], y[~msci]); b, tb, _ = HR.ols(day, y)
    yr = y.groupby(y.index.year).mean(); yy = yr[yr.index >= 2019]; slope = float(np.polyfit(yy.index.values, yy.values * 1e4, 1)[0]); early, late = y[y.index < "2024-01-01"].mean(), y[y.index >= "2024-01-01"].mean()
    c1, c2, c3 = t1 >= 2, t2 >= 2, (b > 0 and tb >= 3); real = (c1 + c2 + c3) >= 2; keep = slope >= 0 and late >= 0.75 * early
    up, dn = y[day > 0], y[day <= 0]
    out = ["# #1730：假設 H142 港股最後五分鐘＋收市競價升幅嘅來源", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；y＝恒指 16:00 嗰根收市 ÷ 15:55 嗰根收市 − 1；2018-11–2026-10 兩地都開市 {len(y)} 日；單位：點子；只讀研究", "",
           f"- 全期：恒指 {bp(y.mean())}（t {ts(y):+.2f}，為正 {100 * (y > 0).mean():.0f}%，標準差 {1e4 * y.std():.1f}）；盈富 {bp(ye.mean())}（t {ts(ye):+.2f}，為正 {100 * (ye > 0).mean():.0f}%）", "",
           "| 檢驗 | 結果 | 過？ |", "|---|---|---|",
           f"| (1) 月尾最後一個交易日 對 其他日子 | {bp(y[me].mean())}（{int(me.sum())} 日） 對 {bp(y[~me].mean())}；差 t {t1:+.2f} | {'✓' if c1 else '✗'} |",
           f"| (2) MSCI 季檢生效日 對 其他日子 | {bp(y[msci].mean())}（{int(msci.sum())} 日） 對 {bp(y[~msci].mean())}；差 t {t2:+.2f} | {'✓' if c2 else '✗'} |",
           f"| (3) y 對當日 09:30→15:55 回報嘅斜率 | {b:+.4f}（White t {tb:+.2f}）；升市日 {bp(up.mean())}、跌市日 {bp(dn.mean())} | {'✓' if c3 else '✗'} |",
           "", "- 按年平均（恒指）：" + "、".join(f"{k} {bp(v)}" for k, v in yr.items()), "- 按年平均（盈富）：" + "、".join(f"{k} {bp(v)}" for k, v in ye.groupby(ye.index.year).mean().items()),
           f"- 冇減弱？2019 起按年斜率 {slope:+.2f} 點子／年；2018–2023 平均 {bp(early)}、2024–2026 平均 {bp(late)} → {'✓' if keep else '✗'}",
           f"- 判斷：**{'支持「真買盤」' if real else '唔支持「真買盤」（似報價假象或者同資金流無關）'}；{'冇減弱' if keep else '有減弱'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
