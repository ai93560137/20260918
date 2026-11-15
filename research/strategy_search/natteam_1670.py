"""[IDEAS #1670] 假設 H83：A 股上午大跌，下午有冇「國家隊」托市反彈。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/natteam_1670.py → NATTEAM_1670.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "NATTEAM_1670.md")
COST, CUT = 0.0004, "2023-10-01"


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))) if len(a) > 5 and len(b) > 5 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    s, _ = FX.load("CHIIDXUSD"); bj = s.index.tz_convert("Asia/Shanghai"); df = pd.DataFrame({"r": s.values, "h": bj.hour, "d": bj.normalize().tz_localize(None)}); df = df[(df.d <= "2026-10-31") & (df.r.abs() < 0.08) & (df.d.dt.dayofweek < 5)]
    P = df.pivot_table(index="d", columns="h", values="r", aggfunc="first").dropna(subset=[9, 10, 11, 13, 14]); J = pd.DataFrame({"M": P[[9, 10, 11]].sum(axis=1), "A": P[[13, 14]].sum(axis=1)})
    out = ["# #1670：假設 H83 A 股上午大跌，下午有冇「國家隊」托市反彈", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy A50 CFD 每小時買入價；{J.index[0]:%Y-%m}–{J.index[-1]:%Y-%m}，{len(J)} 日；M＝9–12 點；A＝13–15 點；只讀研究", "",
           "| 期間 | M ≤ −1%：日數 | 下午 A（t） | 為正 | M ≥ +1%：日數 | 下午 A（t） | 跌 − 升（Welch t） | M ≤ −2%：A（t，日數） | 全部日子 A | M 同 A 相關 |", "|---|---|---|---|---|---|---|---|---|---|"]
    R = {}
    for lab, lo, hi in ((f"{J.index[0]:%Y}–2023-09", "2000", CUT), ("2023-10–2026-10", CUT, "2027"), ("最近 1 年", "2025-11", "2027")):
        q = J[(J.index >= lo) & (J.index < hi)]; dn, up, d2 = q.A[q.M <= -0.01], q.A[q.M >= 0.01], q.A[q.M <= -0.02]; R[lab] = dn
        out.append(f"| {lab} | {len(dn)} | {pc(dn.mean())}（{ts(dn):+.2f}） | {100 * (dn > 0).mean():.0f}% | {len(up)} | {pc(up.mean())}（{ts(up):+.2f}） | {pc(dn.mean() - up.mean())}（{welch(dn, up):+.2f}） | {pc(d2.mean())}（{ts(d2):+.2f}，{len(d2)}） | {pc(q.A.mean())} | {np.corrcoef(q.M, q.A)[0, 1]:+.3f} |")
    k = list(R); a, b = R[k[0]], R[k[1]]; q = J[J.index >= CUT]; up = q.A[q.M >= 0.01]; sup = b.mean() > 0 and ts(b) >= 2.5 and welch(b, up) >= 2; strg = welch(b, a) >= 2; mon = sup and (b - COST).mean() > 0 and ts(b - COST) >= 2
    out += ["", f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}（之後 − 之前 Welch t {welch(b, a):+.2f}）；賺錢 {'✓' if mon else '✗'}（扣成本 {pc((b - COST).mean())}，t {ts(b - COST):+.2f}）", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('❌ 證偽' if b.mean() <= 0 else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
