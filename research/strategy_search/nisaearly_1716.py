"""[IDEAS #1716] 假設 H129：新 NISA 第 2 營業日——2026 年效應係咪提早咗。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisaearly_1716.py → NISAEARLY_1716.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "xau"))
import fixmin_1700 as FM   # noqa: E402
import trend_nisafix as NX  # noqa: E402

OUT = os.path.join(HERE, "NISAEARLY_1716.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    t, c = FM.load("USDJPY"); b2 = pd.DatetimeIndex([pd.Timestamp(NX.trade_day(y, m)) for y in (2024, 2025, 2026) for m in range(1, 13) if (y, m) <= (2026, 10)])
    base = np.array([int(pd.Timestamp(d).tz_localize("Asia/Tokyo").timestamp()) for d in b2]); P = lambda mins: FM.px_at(t, c, base + mins * 60)  # noqa: E731
    R = pd.DataFrame({"0600-0900": P(540) / P(360) - 1, "0800-0900": P(540) / P(480) - 1, "0900-0955": P(595) / P(540) - 1, "0600-0955": P(595) / P(360) - 1}, index=b2)
    y26 = R.index.year == 2026; out = ["# #1716：假設 H129 新 NISA 第 2 營業日——2026 年效應係咪提早咗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；USDJPY 券商 M1；東京時間；單位：點子；只讀研究", "",
                                       "| 窗 | 2024–2025（t，次數） | 2026（t，次數） | 差（兩樣本 t） |", "|---|---|---|---|"]
    def welch(a, b):
        a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))
    for k in R:
        a, b = R[k][~y26], R[k][y26]; out.append(f"| {k} | {bp(a.mean())}（{ts(a):+.2f}，{int(a.count())}） | {bp(b.mean())}（{ts(b):+.2f}，{int(b.count())}） | {bp(b.mean() - a.mean())}（{welch(b, a):+.2f}） |")
    e = R["0600-0900"]; ok = e[y26].mean() > 0 and welch(e[y26], e[~y26]) >= 2.0 and R["0600-0955"][y26].mean() >= 0.0005
    out += ["", "每 15 分鐘累計路徑（由 06:00 起，點子）：", "", "| 東京時間 | " + " | ".join(f"{m // 60:02d}:{m % 60:02d}" for m in range(375, 631, 15)) + " |", "|---|" + "---|" * len(range(375, 631, 15))]
    for lab, mask in (("2024", R.index.year == 2024), ("2025", R.index.year == 2025), ("2026", y26)):
        out.append(f"| {lab} | " + " | ".join(bp(pd.Series(P(m) / P(360) - 1, index=b2)[mask].mean()) for m in range(375, 631, 15)) + " |")
    out += ["", f"- 判決：**{'線索：2026 年升幅提早咗（只有 10 次，唔改真倉規則）' if ok else '❌ 冇證據顯示效應提早咗'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
