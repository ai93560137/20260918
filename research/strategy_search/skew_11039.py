"""[IDEAS #11039] 假設 R40：CBOE SKEW 高之後標普偏弱？規格同門檻以 IDEAS 預先登記為準（11-17 12:08 UTC），只測一次。
用法：python3 research/strategy_search/skew_11039.py → SKEW_11039.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H     # noqa: E402
import hkctrl_1661 as HC  # noqa: E402

OUT = os.path.join(HERE, "SKEW_11039.md")
START, END, TC, SPLIT = "2009-01-01", "2026-10-31", 0.0002, "2018-01-01"


def monthly():
    sk, _ = H.fetch("^SKEW"); sp, dv = H.fetch("SPY")
    div = dv.reindex(sp.index).fillna(0); r = (sp + div) / sp.shift(1) - 1   # 總回報
    eq = (1 + r.fillna(0)).cumprod()
    m = pd.concat([sk.rename("sk"), eq.rename("px")], axis=1).ffill(limit=3); m = m[m.index <= END].resample("ME").last()
    m["r"] = m.px.pct_change(); m["p"] = [float((m.sk.iloc[max(0, i - 24):i] < m.sk.iloc[i]).mean()) if i >= 24 else np.nan for i in range(len(m))]
    return m


def strat(m, thr):
    pos = (m.p < thr).astype(float).where(m.p.notna()).shift(1); x = pos * m.r - TC * pos.diff().abs().fillna(0)
    ok = (x.index >= START) & pos.notna(); return x[ok], m.r[ok], pos[ok]


def alpha(x, r):
    b, t = HC.nw(np.column_stack([np.ones(len(x)), r.values]), x.values, lag=3); return float(b[0]), float(t[0])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    m = monthly(); X, R, pos = strat(m, 2 / 3); a, t = alpha(X, R)
    hi, lo = R[pos == 0], R[pos == 1]; tw = float((hi.mean() - lo.mean()) / np.sqrt(hi.var(ddof=1) / len(hi) + lo.var(ddof=1) / len(lo)))
    A, B = X.index < SPLIT, X.index >= SPLIT; aA, tA = alpha(X[A], R[A]); aB, tB = alpha(X[B], R[B])
    l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"; X8, R8, _ = strat(m, 0.8); a8, t8 = alpha(X8, R8)
    c1 = a > 0 and t >= 2.5; c2 = tw <= -2.5; c3 = aA > 0 and aB > 0; c4 = X[l3].sum() >= R[l3].sum() - 0.02 and X[l12].sum() >= R[l12].sum() - 0.02; c5 = a8 > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11039：假設 R40 CBOE SKEW 高之後標普偏弱？", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo ^SKEW、SPY 總回報；月尾 SKEW 喺過去 24 個月百分位 ≥ 2/3 → 下個月空倉；扣 0.02%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 組 | 月數 | SPY 下個月平均 | 為正 |", "|---|---|---|---|",
           f"| 高 SKEW 之後 | {len(hi)} | {pc(hi.mean())} | {100 * (hi > 0).mean():.0f}% |", f"| 其他月份之後 | {len(lo)} | {pc(lo.mean())} | {100 * (lo > 0).mean():.0f}% |", "",
           f"- 差 {pc(hi.mean() - lo.mean())}（Welch t {tw:+.2f}）", "",
           "| 策略 | alpha 年化 | t |", "|---|---|---|",
           f"| **全期** | {pc(a * 12)} | {t:+.2f} |", f"| 前半（–2017） | {pc(aA * 12)} | {tA:+.2f} |", f"| 後半（2018 起） | {pc(aB * 12)} | {tB:+.2f} |", f"| 門檻 0.8 | {pc(a8 * 12)} | {t8:+.2f} |", "",
           f"- 最近 3 年：策略 {pc(X[l3].sum())}、持有 {pc(R[l3].sum())}；最近 12 個月：策略 {pc(X[l12].sum())}、持有 {pc(R[l12].sum())}",
           f"- 只報反方向：高 SKEW 之後平均 {'高過' if hi.mean() > lo.mean() else '低過'}其他月份",
           f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) Welch ≤ −2.5：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 近年唔落後太多：{'✓' if c4 else '✗'}；(5) 門檻 0.8：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
