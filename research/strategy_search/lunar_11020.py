"""[IDEAS #11020] 假設 R21：月相效應（新月 ±7 日減其餘日子）發表後 12 國面板（Dichev–Janes 2003）。
規格同門檻以 IDEAS 預先登記為準（11-16 22:25 UTC），只測一次。
用法：python3 research/strategy_search/lunar_11020.py → LUNAR_11020.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402
import xsmom_11011 as X      # noqa: E402  股指清單

OUT = os.path.join(HERE, "LUNAR_11020.md")
SYN = 29.530588853
REF = pd.Timestamp("2000-01-06 18:14")
NAMES = dict(zip(X.EQ, ["標普", "納指", "恒指", "日經", "DAX", "富時", "歐元區 50", "澳洲", "韓國", "台灣", "印度", "巴西"]))


def daily(tk):
    t, c = DR.load(tk)
    s = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize()); s = s[~s.index.duplicated()].sort_index()
    return s.pct_change().where(lambda r: r.abs() < 0.25).dropna()


def new_moon_window(idx):
    age = ((idx + pd.Timedelta(hours=12) - REF) / pd.Timedelta(days=1)) % SYN   # 以當日中午計月齡
    dist = np.minimum(age, SYN - age)
    return pd.Series(dist <= 7, index=idx)


def welch(a, b):
    if len(a) < 30 or len(b) < 30:
        return float("nan")
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    R = pd.DataFrame({k: daily(k) for k in X.EQ}); R = R[R.index <= "2026-10-31"]
    nm = new_moon_window(R.index); panel = R.mean(axis=1, skipna=True)
    pre, post = R.index < "2002-01-01", R.index >= "2003-01-01"
    def d(mask, s=panel):
        a, b = s[mask & nm.values].dropna(), s[mask & ~nm.values].dropna(); return a.mean() - b.mean(), welch(a, b)
    dpr, tpr = d(pre); dpo, tpo = d(post); d3, _ = d(R.index >= "2023-11-01"); d12, _ = d(R.index >= "2025-11-01")
    rows = [(NAMES[k],) + d(pre, R[k]) + d(post, R[k]) for k in X.EQ]
    npos = sum(r[3] > 0 for r in rows)
    c1 = dpo > 0 and tpo >= 2.5; c2 = npos >= 9; c3 = dpo >= 0.8 * dpr; c4 = d3 > 0 and d12 > 0
    ok = c1 and c2 and c3 and c4
    out = ["# #11020：假設 R21 月相效應（新月 ±7 日減其餘）發表後 12 國面板", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；朔望月 {SYN} 日、參考新月 2000-01-06 18:14 UTC；單位：點子／日；只讀研究，只測一次", "",
           "| 段 | 新月窗減滿月窗 | Welch t |", "|---|---|---|",
           f"| 發表前（–2001） | {bp(dpr)} | {tpr:+.2f} |", f"| **發表後 2003–2026** | {bp(dpo)} | {tpo:+.2f} |", f"| 最近 3 年 | {bp(d3)} | |", f"| 最近 12 個月 | {bp(d12)} | |", "",
           "| 國家 | 發表前差（t） | 發表後差（t） |", "|---|---|---|"]
    out += [f"| {r[0]} | {bp(r[1])}（{r[2]:+.2f}） | {bp(r[3])}（{r[4]:+.2f}） |" for r in rows]
    out += ["", f"- (1) 發表後 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) ≥ 9 國正：{'✓' if c2 else '✗'}（{npos}/12）；(3) 後 ≥ 前 0.8：{'✓' if c3 else '✗'}；(4) 最近 3 年／12 個月：{'✓' if c4 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
