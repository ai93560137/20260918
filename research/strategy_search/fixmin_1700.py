"""[IDEAS #1700] 假設 H113：分鐘數據——各個定盤前後 30 分鐘有冇固定方向。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/fixmin_1700.py → FIXMIN_1700.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import data_cache as DC  # noqa: E402

OUT = os.path.join(HERE, "FIXMIN_1700.md")
SYM = {"XAUUSD": 0.00015, "XAGUSD": 0.0004, "EURUSD": 0.00008, "GBPUSD": 0.00008, "USDJPY": 0.00008, "AUDUSD": 0.00008, "USDCAD": 0.00008, "USDCHF": 0.00008, "NZDUSD": 0.00008, "EURJPY": 0.00012, "GBPJPY": 0.00012}
FIX = {"東京 9:55": ("Asia/Tokyo", 9, 55), "倫敦 10:30": ("Europe/London", 10, 30), "倫敦 12:00": ("Europe/London", 12, 0), "倫敦 13:15": ("Europe/London", 13, 15), "倫敦 15:00": ("Europe/London", 15, 0), "倫敦 16:00": ("Europe/London", 16, 0), "紐約 10:00": ("America/New_York", 10, 0)}
SPLIT = pd.Timestamp("2024-09-01")


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 60 and x.std() > 0 else 0.0


def load(sym):
    parts = [DC.get(f"mt5x/{sym}_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]; t = np.concatenate([p["t"] for p in parts if p is not None]); c = np.concatenate([p["c"] for p in parts if p is not None]); o = np.argsort(t); return t[o], c[o]


def px_at(t, c, x):
    """x 嗰刻嘅價＝最後一根喺 x 之前開始嘅 M1 收市（棒開始時間 < x；同 fund_1470.close_px 一致）。11-15 修正：之前用咗「開始時間 ≤ x」，即係遲咗一分鐘。"""
    k = np.searchsorted(t, x, side="left") - 1; ok = (k >= 0) & (x - t[np.clip(k, 0, None)] <= 360); return np.where(ok, c[np.clip(k, 0, None)], np.nan)


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    days = pd.bdate_range("2022-08-08", "2026-10-30"); rows, n = [], 0
    for sym, cost in SYM.items():
        t, c = load(sym)
        for fn, (tz, hh, mm) in FIX.items():
            f = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=hh, minutes=mm)).tz_localize(tz).timestamp()) for d in days]); p0, p1, p2 = px_at(t, c, f - 1800), px_at(t, c, f), px_at(t, c, f + 1800)
            for wn, x in (("前 30 分鐘", p1 / p0 - 1), ("後 30 分鐘", p2 / p1 - 1)):
                s = pd.Series(x, index=days).dropna(); s = s[s.abs() < 0.03]; n += 1; a, b, b1 = s[s.index < SPLIT], s[s.index >= SPLIT], s[s.index >= "2025-11-01"]; ta = ts(a)
                if abs(ta) < 3.5:
                    continue
                sg = np.sign(a.mean()); nn = sg * b - cost; val = ts(sg * b) >= 2.5 and sg * b.mean() >= 0.75 * abs(a.mean()) and sg * b1.mean() > 0
                rows.append((sym, fn, wn, a.mean(), ta, b.mean(), ts(b), b1.mean(), nn.mean(), ts(nn), val, val and nn.mean() > 0 and ts(nn) >= 2))
    out = ["# #1700：假設 H113 分鐘數據——各個定盤前後 30 分鐘", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 M1（賣出價）2022-08–2026-10；共 {n} 格；發現（2024-09 前）|t| ≥ 3.5；單位：點子；只讀研究", "",
           "| 品種 | 定盤 | 視窗 | 前半每日（t） | 後半每日（t） | 最近 12 個月 | 後半扣成本（t） | 驗證 | 賺錢 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: -abs(r[4])):
        out.append(f"| {r[0]} | {r[1]} | {r[2]} | {bp(r[3])}（{r[4]:+.2f}） | {bp(r[5])}（{r[6]:+.2f}） | {bp(r[7])} | {bp(r[8])}（{r[9]:+.2f}） | {'✅' if r[10] else '❌'} | {'✅' if r[11] else '❌'} |")
    out += ["" if rows else "（冇任何一格）", f"- 發現 {len(rows)} 格；驗證通過 {sum(r[10] for r in rows)}；賺錢 {sum(r[11] for r in rows)}", f"- 判決：**{'✅ 有發現（要再查）' if any(r[11] for r in rows) else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
