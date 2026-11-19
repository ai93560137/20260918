"""[IDEAS #1709] 假設 H122：分鐘口徑——股指同原油喺開市、收市、結算前後 30 分鐘。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/idxmin_1709.py → IDXMIN_1709.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import data_cache as DC   # noqa: E402
import fixmin_1700 as FM  # noqa: E402

OUT = os.path.join(HERE, "IDXMIN_1709.md")
SYM = {"NAS100": 0.00012, "GER40": 0.00012, "UK100": 0.00012, "CL-OIL": 0.0004, "BTCUSD": 0.0006}
PT = {"紐約 9:30": ("America/New_York", 9, 30), "紐約 15:50": ("America/New_York", 15, 50), "紐約 16:00": ("America/New_York", 16, 0), "倫敦 8:00": ("Europe/London", 8, 0), "倫敦 16:35": ("Europe/London", 16, 35), "紐約 14:30": ("America/New_York", 14, 30)}


def load(sym):
    parts = [DC.get(f"mt5x/{sym}_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]; parts = [p for p in parts if p is not None]; t = np.concatenate([p["t"] for p in parts]); c = np.concatenate([p["c"] for p in parts]); o = np.argsort(t); return t[o], c[o]


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    days = pd.bdate_range("2022-08-08", "2026-10-30"); rows, n = [], 0
    for sym, cost in SYM.items():
        t, c = load(sym)
        for fn, (tz, hh, mm) in PT.items():
            f = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=hh, minutes=mm)).tz_localize(tz).timestamp()) for d in days]); p0, p1, p2 = FM.px_at(t, c, f - 1800), FM.px_at(t, c, f), FM.px_at(t, c, f + 1800)
            for wn, x in (("前 30 分鐘", p1 / p0 - 1), ("後 30 分鐘", p2 / p1 - 1)):
                s = pd.Series(x, index=days).dropna(); s = s[s.abs() < 0.05]; n += 1
                if len(s) < 400:
                    continue
                a, b, b1 = s[s.index < FM.SPLIT], s[s.index >= FM.SPLIT], s[s.index >= "2025-11-01"]; ta = FM.ts(a)
                if abs(ta) < 3.5:
                    continue
                sg = np.sign(a.mean()); nn = sg * b - cost; val = FM.ts(sg * b) >= 2.5 and sg * b.mean() >= 0.75 * abs(a.mean()) and sg * b1.mean() > 0
                rows.append((sym, fn, wn, a.mean(), ta, b.mean(), FM.ts(b), b1.mean(), nn.mean(), FM.ts(nn), val, val and nn.mean() > 0 and FM.ts(nn) >= 2))
    out = ["# #1709：假設 H122 分鐘口徑——股指同原油喺開市、收市、結算前後 30 分鐘", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 M1（賣出價）2022-08–2026-10；共 {n} 格；發現（2024-09 前）|t| ≥ 3.5；單位：點子；只讀研究", "",
           "| 品種 | 時點 | 視窗 | 前半（t） | 後半（t） | 最近 12 個月 | 後半扣成本（t） | 驗證 | 賺錢 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r[0]} | {r[1]} | {r[2]} | {bp(r[3])}（{r[4]:+.2f}） | {bp(r[5])}（{r[6]:+.2f}） | {bp(r[7])} | {bp(r[8])}（{r[9]:+.2f}） | {'✅' if r[10] else '❌'} | {'✅' if r[11] else '❌'} |")
    out += ["" if rows else "（冇任何一格）", f"- 發現 {len(rows)} 格；驗證通過 {sum(r[10] for r in rows)}；賺錢 {sum(r[11] for r in rows)}", f"- 判決：**{'✅ 有發現（要再查）' if any(r[11] for r in rows) else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
