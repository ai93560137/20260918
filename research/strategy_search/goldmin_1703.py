"""[IDEAS #1703] 假設 H116：黃金／白銀——上海同紐約期貨開收市前後 30 分鐘（分鐘口徑）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/goldmin_1703.py → GOLDMIN_1703.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM  # noqa: E402

OUT = os.path.join(HERE, "GOLDMIN_1703.md")
SYM = {"XAUUSD": 0.00015, "XAGUSD": 0.0004}
PT = {"北京 9:00": ("Asia/Shanghai", 9, 0), "北京 10:15": ("Asia/Shanghai", 10, 15), "北京 14:15": ("Asia/Shanghai", 14, 15), "北京 21:00": ("Asia/Shanghai", 21, 0), "紐約 8:20": ("America/New_York", 8, 20), "紐約 13:30": ("America/New_York", 13, 30)}


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    days = pd.bdate_range("2022-08-08", "2026-10-30"); rows = []
    for sym, cost in SYM.items():
        t, c = FM.load(sym)
        for fn, (tz, hh, mm) in PT.items():
            f = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=hh, minutes=mm)).tz_localize(tz).timestamp()) for d in days]); p0, p1, p2 = FM.px_at(t, c, f - 1800), FM.px_at(t, c, f), FM.px_at(t, c, f + 1800)
            for wn, x in (("前 30 分鐘", p1 / p0 - 1), ("後 30 分鐘", p2 / p1 - 1)):
                s = pd.Series(x, index=days).dropna(); s = s[s.abs() < 0.03]; a, b, b1 = s[s.index < FM.SPLIT], s[s.index >= FM.SPLIT], s[s.index >= "2025-11-01"]; ta, tb = FM.ts(a), FM.ts(b); sg = np.sign(a.mean()); nn = sg * b - cost
                val = abs(ta) >= 3.2 and FM.ts(sg * b) >= 2.5 and sg * b.mean() >= 0.75 * abs(a.mean()) and sg * b1.mean() > 0
                rows.append((sym, fn, wn, a.mean(), ta, b.mean(), tb, b1.mean(), nn.mean(), FM.ts(nn), val, val and nn.mean() > 0 and FM.ts(nn) >= 2, abs(tb) >= 3.5 and abs(ta) < 1))
    out = ["# #1703：假設 H116 黃金／白銀——上海同紐約期貨開收市前後 30 分鐘", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 M1（賣出價）2022-08–2026-10；分割點 2024-09；單位：點子；只讀研究", "",
           "| 品種 | 時點 | 視窗 | 前半（t） | 後半（t） | 最近 12 個月 | 後半扣成本（t） | 驗證 | 賺錢 | 只喺後半出現 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r[0]} | {r[1]} | {r[2]} | {bp(r[3])}（{r[4]:+.2f}） | {bp(r[5])}（{r[6]:+.2f}） | {bp(r[7])} | {bp(r[8])}（{r[9]:+.2f}） | {'✅' if r[10] else '❌'} | {'✅' if r[11] else '❌'} | {'⚠️' if r[12] else ''} |")
    out += ["", f"- 前半 |t| ≥ 3.2：{sum(abs(r[4]) >= 3.2 for r in rows)} 格；驗證通過 {sum(r[10] for r in rows)}；賺錢 {sum(r[11] for r in rows)}；只喺後半出現 {sum(r[12] for r in rows)}", f"- 判決：**{'✅ 有發現（要再查）' if any(r[11] for r in rows) else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
