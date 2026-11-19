"""[IDEAS #1692] 假設 H105：日本新 NISA 每月定投 → 月頭東京定盤前美元兌日圓偏強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisa_1692.py → NISA_1692.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import localfix_1587 as LF  # noqa: E402

OUT = os.path.join(HERE, "NISA_1692.md")
COST = 0.00008


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    w = LF.win("USDJPY", "Asia/Tokyo", (9,)); w = w[w.index >= "2016-01-01"]; w8 = LF.win("USDJPY", "Asia/Tokyo", (8,)).reindex(w.index); k = w.groupby(w.index.to_period("M")).cumcount(); ms = k < 3; new = w.index >= "2024-01-01"
    out = ["# #1692：假設 H105 新 NISA 月頭 → 東京 9–10 點美元兌日圓", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy USDJPY 每小時買入價；W＝東京 9–10 點回報；月頭日＝每月第 1–3 個東京平日；單位：點子；只讀研究", "",
           "| 期間 | 月頭日數 | 月頭日 W（t） | 其他日子 W（t） | 月頭 − 其他（Welch t） | 第 1 日 | 第 2 日 | 第 3 日 | 月頭日 8–9 點 |", "|---|---|---|---|---|---|---|---|---|"]
    for lab, m in (("2016–2023", ~new), ("2024-01 起", new), ("2024", (w.index >= "2024") & (w.index < "2025")), ("2025–2026", w.index >= "2025-01-01")):
        a, b = w[m & ms], w[m & ~ms]
        out.append(f"| {lab} | {len(a)} | {bp(a.mean())}（{ts(a):+.2f}） | {bp(b.mean())}（{ts(b):+.2f}） | {bp(a.mean() - b.mean())}（{welch(a, b):+.2f}） | " + " | ".join(bp(w[m & (k == j)].mean()) for j in range(3)) + f" | {bp(w8[m & ms].mean())} |")
    a, old, oth = w[new & ms], w[~new & ms], w[new & ~ms]; sup = a.mean() > 0 and ts(a) >= 2.5 and welch(a, old) >= 2 and welch(a, oth) >= 2; strg = w[(w.index >= "2025-01-01") & ms].mean() >= w[(w.index >= "2024") & (w.index < "2025") & ms].mean(); mon = sup and (a - COST).mean() > 0 and ts(a - COST) >= 2
    out += ["", f"- 2024 起月頭日對比 2016–2023 月頭日：Welch t {welch(a, old):+.2f}；支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現' if mon else ('❌ 證偽' if a.mean() <= 0 else '❌ 未過')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
