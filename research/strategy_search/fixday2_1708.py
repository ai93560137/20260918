"""[IDEAS #1708] 假設 H121：分鐘口徑「每月第幾個營業日 × 倫敦 4 點／歐洲央行定盤前」掃描。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/fixday2_1708.py → FIXDAY2_1708.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM  # noqa: E402

OUT = os.path.join(HERE, "FIXDAY2_1708.md")
SYM = {"EURUSD": 0.00008, "GBPUSD": 0.00008, "AUDUSD": 0.00008, "NZDUSD": 0.00008, "USDJPY": 0.00008, "USDCAD": 0.00008, "USDCHF": 0.00008, "EURJPY": 0.00012, "GBPJPY": 0.00012}
WIN = {"倫敦 15:30→16:00": (16, 0, 30), "倫敦 12:15→13:15": (13, 15, 60)}


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else 0.0


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    days = pd.bdate_range("2022-08-08", "2026-10-30"); per = days.to_period("M"); k = pd.Series(days, index=days).groupby(per).cumcount() + 1; kr = pd.Series(days[::-1], index=days[::-1]).groupby(per[::-1]).cumcount() + 1; kr = kr.reindex(days); rows, n = [], 0
    for sym, cost in SYM.items():
        t, c = FM.load(sym)
        for wn, (hh, mm, ln) in WIN.items():
            f = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=hh, minutes=mm)).tz_localize("Europe/London").timestamp()) for d in days]); p0, p1, p2 = FM.px_at(t, c, f - ln * 60), FM.px_at(t, c, f), FM.px_at(t, c, f + 300)
            pre = pd.Series(p1 / p0 - 1, index=days); post = pd.Series(p2 / p1 - 1, index=days); ok = pre.notna() & (pre.abs() < 0.02)
            for lab, m in [(f"第 {j} 個", (k == j).values) for j in range(1, 11)] + [(f"倒數第 {j} 個", (kr == j).values) for j in range(1, 6)]:
                x = pre[ok & m]; n += 1; tt = ts(x)
                if abs(tt) < 4.0:
                    continue
                a, b = x[x.index < "2024-09-01"], x[x.index >= "2024-09-01"]; sg = np.sign(x.mean()); pp = post[ok & m]; nn = sg * x - cost
                val = a.mean() * b.mean() > 0 and abs(ts(a)) >= 2 and abs(ts(b)) >= 2
                rows.append((sym, wn, lab, len(x), x.mean(), tt, a.mean(), ts(a), b.mean(), ts(b), pp.mean(), ts(pp), nn.mean(), ts(nn), val))
    out = ["# #1708：假設 H121 分鐘口徑「每月第幾個營業日 × 倫敦定盤前」掃描", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 M1 2022-08–2026-10；共 {n} 格；發現 |t| ≥ 4.0；單位：點子；只讀研究", "",
           "| 貨幣對 | 視窗 | 日子 | 次數 | 全期（t） | 前段（t） | 後段（t） | 定盤後 5 分鐘（t） | 扣成本（t） | 兩段同號顯著 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {bp(r[4])}（{r[5]:+.2f}） | {bp(r[6])}（{r[7]:+.2f}） | {bp(r[8])}（{r[9]:+.2f}） | {bp(r[10])}（{r[11]:+.2f}） | {bp(r[12])}（{r[13]:+.2f}） | {'✅' if r[14] else '❌'} |")
    good = [r for r in rows if r[14] and r[13] >= 3 and r[2] != "倒數第 1 個"]
    out += ["" if rows else "（冇任何一格）", f"- 發現 {len(rows)} 格；兩段同號顯著 {sum(r[14] for r in rows)}；扣成本 t ≥ 3 而且唔係月尾最後一日 {len(good)}", f"- 判決：**{'✅ 有發現（要再查）' if good else '❌ 冇新發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
