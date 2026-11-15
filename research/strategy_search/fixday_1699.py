"""[IDEAS #1699] 假設 H112：「每月第幾個營業日 × 定盤時段」機械式掃描。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/fixday_1699.py → FIXDAY_1699.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import localfix_1587 as LF  # noqa: E402

OUT = os.path.join(HERE, "FIXDAY_1699.md")
PAIRS = ["EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDJPY", "USDCAD", "USDCHF"]
WIN = {"東京 9–10 點": ("Asia/Tokyo", (9,)), "倫敦 12–13 點": ("Europe/London", (12,)), "倫敦 15–16 點": ("Europe/London", (15,))}
COST, SPLIT = 0.0001, "2019-01-01"


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 30 and x.std() > 0 else 0.0


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    rows, late, n = [], [], 0
    for s in PAIRS:
        for wn, (tz, hrs) in WIN.items():
            w = LF.win(s, tz, hrs); w = w[(w.index >= "2010-01-01") & (w.abs() < 0.02)]; per = w.index.to_period("M"); k = w.groupby(per).cumcount() + 1; kr = w.iloc[::-1].groupby(per[::-1]).cumcount()[::-1] + 1
            for lab, m in [(f"第 {j} 個", k == j) for j in range(1, 11)] + [(f"倒數第 {j} 個", kr == j) for j in range(1, 6)]:
                x = w[m]; n += 1; a, b, b3 = x[x.index < SPLIT], x[x.index >= SPLIT], x[x.index >= "2023-11-01"]; ta, tb = ts(a), ts(b)
                if abs(ta) >= 3.5:
                    sg = np.sign(a.mean()); nn = sg * b - COST; val = ts(sg * b) >= 2.5 and sg * b.mean() >= 0.75 * abs(a.mean()) and sg * b3.mean() > 0
                    rows.append((s, wn, lab, a.mean(), ta, b.mean(), tb, b3.mean(), nn.mean(), ts(nn), val, val and nn.mean() > 0 and ts(nn) >= 2))
                if abs(tb) >= 3.5 and abs(ta) < 1:
                    late.append((s, wn, lab, a.mean(), ta, b.mean(), tb, b3.mean(), len(b)))
    out = ["# #1699：假設 H112「每月第幾個營業日 × 定盤時段」機械式掃描", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價 2010-01–2026-10；營業日＝平日（唔扣假期）；共 {n} 格；單位：點子；只讀研究", "",
           "## 前半發現（|t| ≥ 3.5）→ 後半驗證", "", "| 貨幣對 | 視窗 | 日子 | 前半（t） | 後半（t） | 最近 3 年 | 後半扣成本（t） | 驗證 | 賺錢 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r[0]} | {r[1]} | {r[2]} | {bp(r[3])}（{r[4]:+.2f}） | {bp(r[5])}（{r[6]:+.2f}） | {bp(r[7])} | {bp(r[8])}（{r[9]:+.2f}） | {'✅' if r[10] else '❌'} | {'✅' if r[11] else '❌'} |")
    out += ["" if rows else "（冇任何一格）", "", "## 只喺後半出現（後半 |t| ≥ 3.5、前半 |t| < 1；只作線索）", "", "| 貨幣對 | 視窗 | 日子 | 前半（t） | 後半（t，次數） | 最近 3 年 | 備註 |", "|---|---|---|---|---|---|---|"]
    for r in late:
        seen = "已知（#1693 用平日口徑）" if (r[0] == "USDJPY" and r[1].startswith("東京") and r[2] in ("第 1 個", "第 2 個", "第 3 個", "第 4 個", "第 5 個")) else ""
        out.append(f"| {r[0]} | {r[1]} | {r[2]} | {bp(r[3])}（{r[4]:+.2f}） | {bp(r[5])}（{r[6]:+.2f}，{r[8]}） | {bp(r[7])} | {seen} |")
    out += ["" if late else "（冇任何一格）", f"- 前半發現 {len(rows)} 格；驗證通過 {sum(r[10] for r in rows)}；賺錢 {sum(r[11] for r in rows)}；只喺後半出現 {len(late)} 格（隨機預期約 {n * 0.0005 * 0.68:.2f} 格）", f"- 判決：**{'✅ 有發現（要再查）' if any(r[11] for r in rows) else '❌ 冇過關嘅格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
