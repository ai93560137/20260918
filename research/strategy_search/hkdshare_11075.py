"""[IDEAS #11075] 假設 R76：港元存款佔比下降 → 之後恒指偏弱。規格同門檻以 IDEAS 預先登記為準（11-17 13:12 UTC），只測一次。
用法：python3 research/strategy_search/hkdshare_11075.py → HKDSHARE_11075.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "HKDSHARE_11075.md")
START, END, TC, SPLIT = "1998-06-01", "2026-10-31", 0.0010, "2012-01-01"


def signal():
    d = pd.read_csv(os.path.join(HERE, "..", "macro_data", "hkma_deposits_by_currency.csv")); d.index = pd.PeriodIndex(d.end_of_month, freq="M").to_timestamp("M")
    S = d.deposits_hkd / d.deposits_all; D = S - S.shift(3); return D.shift(2)   # m 月數據 m+2 月尾先用


def run(tk, D):
    r = PM.series(tk); r = r[r.index <= END].resample("ME").last().pct_change(fill_method=None)
    sig = D.reindex(r.index); pos = (sig > 0).astype(float).where(sig.notna()).shift(1)
    x = pos * r - TC * pos.diff().abs().fillna(0); ok = (x.index >= START) & pos.notna() & r.notna(); return x[ok], r[ok], sig.shift(1)[ok]


def alpha(x, r):
    b, t = HC.nw(np.column_stack([np.ones(len(x)), r.values]), x.values, lag=3); return float(b[0]), float(t[0])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    D = signal(); X, R, Sg = run("^HSI", D); a, t = alpha(X, R); A, B = X.index < SPLIT, X.index >= SPLIT; aA, tA = alpha(X[A], R[A]); aB, tB = alpha(X[B], R[B])
    l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"; a3, t3 = alpha(X[l3], R[l3]); XH, RH, _ = run("^HSCE", D); aH, tH = alpha(XH, RH)
    bs, tsl = HC.nw(np.column_stack([np.ones(len(R)), Sg.values]), R.values, lag=3)
    c1 = a > 0 and t >= 2.5; c2 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c3 = a3 > 0 and X[l12].sum() >= R[l12].sum() - 0.03; c4 = aH > 0; c5 = bs[1] > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11075：假設 R76 港元存款佔比下降 → 之後恒指偏弱", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；金管局客戶存款按貨幣；D＝港元佔比 3 個月變動（m 月數據 m+2 月尾先用）；D > 0 持有恒指；扣 0.10%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           f"- 恒指下個月：D > 0 之後 {pc(R[Sg > 0].mean())}（{int((Sg > 0).sum())} 個月）、D ≤ 0 之後 {pc(R[Sg <= 0].mean())}（{int((Sg <= 0).sum())} 個月）", "",
           "| 檢驗 | alpha 年化 | t |", "|---|---|---|",
           f"| **恒指全期** | {pc(a * 12)} | {t:+.2f} |", f"| 前半（–2011） | {pc(aA * 12)} | {tA:+.2f} |", f"| 後半（2012 起） | {pc(aB * 12)} | {tB:+.2f} |", f"| 最近 3 年 | {pc(a3 * 12)} | {t3:+.2f} |", f"| 國企指數 | {pc(aH * 12)} | {tH:+.2f} |", "",
           f"- 恒指下個月回報對 D 斜率 {bs[1]:+.3f}（t {tsl[1]:+.2f}）；最近 12 個月 策略 {pc(X[l12].sum())}、持有 {pc(R[l12].sum())}",
           f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 近年：{'✓' if c3 else '✗'}；(4) 國企：{'✓' if c4 else '✗'}；(5) 斜率 > 0：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
