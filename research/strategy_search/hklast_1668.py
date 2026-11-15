"""[IDEAS #1668] 假設 H81：港股槓桿／反向產品收市前再平衡——恒指最後一個鐘順住當日方向。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hklast_1668.py → HKLAST_1668.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "HKLAST_1668.md")
COST = 0.0003


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 15 and x.std() > 0 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    s, _ = FX.load("HKGIDXHKD"); hk = s.index.tz_convert("Asia/Hong_Kong"); df = pd.DataFrame({"r": s.values, "h": hk.hour, "d": hk.normalize().tz_localize(None)}); df = df[(df.d >= "2015-01-01") & (df.d <= "2026-10-31") & (df.r.abs() < 0.08)]
    m = df[df.h.isin([9, 10, 11, 13, 14])]; S = m.groupby("d").r.sum()[m.groupby("d").r.count() == 5]; Lh = df[df.h == 15].set_index("d").r; A = df[df.h == 16].set_index("d").r
    J = pd.concat([S.rename("S"), Lh.rename("L"), A.rename("A")], axis=1).dropna(subset=["S", "L"]); J["x"] = np.sign(J.S) * J.L; J["a"] = np.sign(J.S) * J.A; Q = J[J.S.abs() >= 0.01]
    out = ["# #1668：假設 H81 恒指最後一個鐘順住當日方向（槓桿／反向產品再平衡）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 恒指 CFD 每小時買入價；S＝09:00–15:00；L＝15:00–16:00；X＝sign(S)×L；{len(J)} 日，其中 |S| ≥ 1% {len(Q)} 日；成本 {100 * COST:.2f}%；只讀研究", "",
           "| 期間 | 日數（|S| ≥ 1%） | X（t） | 勝率 | 扣成本（t） | 其中 |S| 1–2%／≥ 2% | 全部日子 X（t） | 16:00 後一個鐘順方向（t） |", "|---|---|---|---|---|---|---|---|"]
    for lab, lo, hi in (("2015–2026", "2015", "2027"), ("2015–2019", "2015", "2020"), ("2020–2026", "2020", "2027"), ("2023–2026", "2023", "2027"), ("最近 2 年", "2024-11", "2027")):
        q = Q[(Q.index >= lo) & (Q.index < hi)]; a = J[(J.index >= lo) & (J.index < hi)]; lo_, hi_ = q.x[q.S.abs() < 0.02], q.x[q.S.abs() >= 0.02]
        out.append(f"| {lab} | {len(q)} | {pc(q.x.mean())}（{ts(q.x):+.2f}） | {100 * (q.x > 0).mean():.0f}% | {pc(q.x.mean() - COST)}（{ts(q.x - COST):+.2f}） | {pc(lo_.mean())}／{pc(hi_.mean())}（{len(hi_)}） | {pc(a.x.mean())}（{ts(a.x):+.2f}） | {pc(q.a.mean())}（{ts(q.a):+.2f}） |")
    a, b, l2 = Q[Q.index < "2020"].x, Q[Q.index >= "2020"].x, Q[Q.index >= "2024-11"].x; qb = Q[Q.index >= "2020"]; sup = b.mean() > 0 and ts(b) >= 3; strg = b.mean() >= a.mean(); dose = qb.x[qb.S.abs() >= 0.02].mean() > qb.x[qb.S.abs() < 0.02].mean(); mon = sup and (b - COST).mean() > 0 and ts(b - COST) >= 2 and (l2 - COST).mean() > 0
    out += ["", f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；劑量 {'✓' if dose else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('❌ 證偽' if b.mean() <= 0 else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
