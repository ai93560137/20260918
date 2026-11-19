"""[IDEAS #11016] 假設 R17：萬聖節效應（11–4 月減 5–10 月）發表後 12 國股指面板。規格同門檻以 IDEAS 預先登記為準（11-16 23:25 UTC），只測一次。
用法：python3 research/strategy_search/halloween_11016.py → HALLOWEEN_11016.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import xsmom_11011 as X  # noqa: E402  月尾收市載入

OUT = os.path.join(HERE, "HALLOWEEN_11016.md")
NAMES = dict(zip(X.EQ, ["標普", "納指", "恒指", "日經", "DAX", "富時", "歐元區 50", "澳洲", "韓國", "台灣", "印度", "巴西"]))


def welch(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    P = pd.DataFrame({k: X.monthly(k) for k in X.EQ}); R = P.pct_change().where(lambda r: r.abs() < 0.5)
    R = R[R.index <= "2026-10-31"]; win = R.index.month.isin([11, 12, 1, 2, 3, 4])
    pre, post = R.index < "2002-11-01", R.index >= "2002-11-01"
    panel = R.mean(axis=1, skipna=True)
    def d(mask, s=panel):
        a, b = s[mask & win].dropna(), s[mask & ~win].dropna(); return a.mean() - b.mean(), welch(a, b), len(a), len(b)
    dpo, tpo, na, nb = d(post); dpr, tpr, _, _ = d(pre)
    l3 = (R.index >= "2023-11-01"); l12 = (R.index >= "2025-11-01")
    d3, _, _, _ = d(l3); d12, _, _, _ = d(l12)
    rows = []
    for k in X.EQ:
        s = R[k]; a, b = s[post & win].dropna(), s[post & ~win].dropna(); a0, b0 = s[pre & win].dropna(), s[pre & ~win].dropna()
        rows.append((NAMES[k], a0.mean() - b0.mean() if len(a0) > 12 else np.nan, len(a0), a.mean() - b.mean(), welch(a, b)))
    npos = sum(r[3] > 0 for r in rows)
    c1 = dpo > 0 and tpo >= 2.5; c2 = npos >= 9; c3 = dpo >= 0.8 * dpr; c4 = d3 > 0 and d12 > 0
    ok = c1 and c2 and c3 and c4
    out = ["# #11016：假設 R17 萬聖節效應（11–4 月減 5–10 月）發表後 12 國面板", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 月尾收市（價格指數）；面板＝每月 12 國等權平均；只讀研究，只測一次", "",
           "| 段 | 冬減夏（每月） | Welch t |", "|---|---|---|",
           f"| 發表前（各有數據起–2002-10） | {pc(dpr)} | {tpr:+.2f} |", f"| **發表後 2002-11–2026-10** | {pc(dpo)} | {tpo:+.2f} |",
           f"| 最近 3 年 | {pc(d3)} | |", f"| 最近 12 個月 | {pc(d12)} | |", "",
           "| 國家 | 發表前冬減夏（冬月數） | 發表後冬減夏 | 發表後 t |", "|---|---|---|---|"]
    out += [f"| {r[0]} | {pc(r[1])}（{r[2]}） | {pc(r[3])} | {r[4]:+.2f} |" for r in rows]
    out += ["", f"- (1) 發表後面板差 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) ≥ 9 國正：{'✓' if c2 else '✗'}（{npos}/12）；(3) 發表後 ≥ 發表前 0.8：{'✓' if c3 else '✗'}；(4) 最近 3 年／12 個月：{'✓' if c4 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
