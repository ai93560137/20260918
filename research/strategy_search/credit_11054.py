"""[IDEAS #11054] 假設 R55：企業債信貸息差擴闊 → 之後一個月股市偏弱。規格同門檻以 IDEAS 預先登記為準（11-17 12:37 UTC），只測一次。
用法：python3 research/strategy_search/credit_11054.py → CREDIT_11054.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H     # noqa: E402
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "CREDIT_11054.md")
LOCAL = os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data")   # 11-17：條款未核實／有版權嘅數據只放本機、唔入 repo
START, END, TC, SPLIT = "1993-02-01", "2026-10-31", 0.0002, "2010-01-01"


def spread():
    y = pd.read_csv(os.path.join(LOCAL, "fred_BAA10Y.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); y.index = pd.to_datetime(y.index)
    m = y[y.index <= END].resample("ME").last(); return m - m.shift(1)


def mret(tk):
    """11-17 修正：第一次跑用 hdiv_1651.fetch，佢寫死由 2007 年先下載，樣本變咗 2007–2026（登記係 1993 起）。
    改用 premia_1453.series（完整歷史）；SPY 總回報用標普總回報指數 ^SP500TR 代替（只差 ETF 管理費），外國指數用價格指數。門檻冇改。"""
    eq = PM.series("^SP500TR" if tk == "SPY" else tk); eq = eq[eq.index <= END]; return eq.resample("ME").last().pct_change()


def run(tk, S):
    r = mret(tk); pos = (S <= 0).astype(float).where(S.notna()).reindex(r.index).shift(1)
    x = pos * r - TC * pos.diff().abs().fillna(0); ok = (x.index >= START) & pos.notna() & r.notna(); return x[ok], r[ok]


def alpha(x, r):
    b, t = HC.nw(np.column_stack([np.ones(len(x)), r.values]), x.values, lag=3); return float(b[0]), float(t[0])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    S = spread(); X, R = run("SPY", S); a, t = alpha(X, R); A, B = X.index < SPLIT, X.index >= SPLIT; aA, tA = alpha(X[A], R[A]); aB, tB = alpha(X[B], R[B])
    l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"; a3, t3 = alpha(X[l3], R[l3])
    others = {}
    for nm, tk in (("DAX", "^GDAXI"), ("日經", "^N225"), ("恒指", "^HSI")):
        xo, ro = run(tk, S); others[nm] = alpha(xo, ro)
    Sx = S.reindex(R.index).shift(1); ok_ = Sx.notna(); bs, tsl = HC.nw(np.column_stack([np.ones(int(ok_.sum())), Sx[ok_].values]), R[ok_].values, lag=3)
    c1 = a > 0 and t >= 2.5; c2 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c3 = X[l3].sum() >= R[l3].sum() - 0.03 and X[l12].sum() >= R[l12].sum() - 0.03 and a3 > 0
    c4 = sum(v[0] > 0 for v in others.values()) >= 2; c5 = bs[1] < 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11054：假設 R55 企業債信貸息差擴闊 → 之後一個月股市", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；S＝FRED BAA10Y 一個月變動；S ≤ 0 → 下個月持有標普（總回報指數 ^SP500TR）；扣 0.02%；第一次跑樣本錯咗（只得 2007 起），修正後重跑、門檻冇改；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 檢驗 | alpha 年化 | t |", "|---|---|---|",
           f"| **SPY 全期** | {pc(a * 12)} | {t:+.2f} |", f"| 前半（–2009） | {pc(aA * 12)} | {tA:+.2f} |", f"| 後半（2010 起） | {pc(aB * 12)} | {tB:+.2f} |", f"| 最近 3 年 | {pc(a3 * 12)} | {t3:+.2f} |"]
    out += [f"| {k} | {pc(v[0] * 12)} | {v[1]:+.2f} |" for k, v in others.items()]
    out += ["", f"- SPY 下個月回報對 S 斜率：每 1 個百分點 {pc(bs[1])}（t {tsl[1]:+.2f}）",
            f"- 最近 3 年：策略 {pc(X[l3].sum())}、持有 {pc(R[l3].sum())}；最近 12 個月：策略 {pc(X[l12].sum())}、持有 {pc(R[l12].sum())}",
            f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 近年：{'✓' if c3 else '✗'}；(4) 外國指數：{'✓' if c4 else '✗'}；(5) 斜率 < 0：{'✓' if c5 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
