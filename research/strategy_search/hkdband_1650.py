"""[IDEAS #1650] 假設 H63：港元喺聯繫匯率區間嘅位置同之後一個月港股——前半搵、後半驗。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hkdband_1650.py → HKDBAND_1650.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "HKDBAND_1650.md")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    fx = PM.series("HKD=X"); fx = fx[(fx > 7.7) & (fx < 7.9)].resample("ME").last(); h = PM.series("^HSI").resample("ME").last().pct_change(); nxt = h.shift(-1); D = pd.DataFrame({"fx": fx, "y": nxt}).dropna(); D = D[(D.index >= "2005-06-30") & (D.index <= "2026-09-30")]
    out = ["# #1650：假設 H63 港元喺聯繫匯率區間嘅位置同之後一個月港股", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；月尾 USDHKD（Yahoo HKD=X）；強方 < 7.78、弱方 > 7.83；Y＝下個月恒指回報；只讀研究", "",
           "| 期間 | 強方月數 | 之後一個月 | 中間月數 | 之後 | 弱方月數 | 之後 | 強 − 弱（Welch t） |", "|---|---|---|---|---|---|---|---|"]
    R = {}
    for lab, a, b in (("發現期 2005-06–2015-12", "2005-06-01", "2015-12-31"), ("驗證期 2016-01–2026-10", "2016-01-01", "2026-10-31")):
        x = D[(D.index >= a) & (D.index <= b)]; s, m, w = x.y[x.fx < 7.78], x.y[(x.fx >= 7.78) & (x.fx <= 7.83)], x.y[x.fx > 7.83]; t = welch(s, w) if min(len(s), len(w)) >= 12 else float("nan"); R[lab] = (len(s), len(w), s.mean() - w.mean() if len(s) and len(w) else float("nan"), t)
        out.append(f"| {lab} | {len(s)} | {pc(s.mean()) if len(s) else '—'} | {len(m)} | {pc(m.mean()) if len(m) else '—'} | {len(w)} | {pc(w.mean()) if len(w) else '—'} | {pc(R[lab][2]) if len(s) and len(w) else '—'}（{t:+.2f}） |")
    k = list(R); ns, nw, d, t = R[k[0]]
    if min(ns, nw) < 12:
        v = "判唔到（發現期強方或者弱方月份少過 12 個）"
    elif abs(t) < 2:
        v = "冇規律（發現期 |t| < 2，按登記停）"
    else:
        _, _, d2, t2 = R[k[1]]; v = "✅ 通過" if (np.sign(d2) == np.sign(d) and np.sign(d) * t2 >= 1.64 and abs(d2) >= abs(d) / 2) else "❌ 唔通過"
    out += ["", f"- 判決：**{v}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
