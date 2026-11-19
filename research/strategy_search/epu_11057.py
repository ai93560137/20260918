"""[IDEAS #11057] 假設 R58：經濟政策不確定性高 → 之後股市回報較高（Brogaard & Detzel 2015 發表後樣本外）。規格同門檻以 IDEAS 預先登記為準（11-17 12:42 UTC），只測一次。
用法：python3 research/strategy_search/epu_11057.py → EPU_11057.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "EPU_11057.md")
START, END, TC, PUB = "1990-01-01", "2026-10-31", 0.0002, "2015-07-01"


def zsig():
    e = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_USEPUINDXM.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna()
    e.index = pd.to_datetime(e.index) + pd.offsets.MonthEnd(0); l = np.log(e); z = (l - l.rolling(60).mean().shift(1)) / l.rolling(60).std().shift(1)
    return z.shift(1)   # m 月數據 m+1 月尾先用 → 索引 = m+1 月尾


def mret(tk):
    s = PM.series(tk); s = s[s.index <= END]; return s.resample("ME").last().pct_change(fill_method=None)


def nwslope(y, x):
    ok = y.notna() & x.notna(); b, t = HC.nw(np.column_stack([np.ones(int(ok.sum())), x[ok].values]), y[ok].values, lag=3); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    z = zsig(); r = mret("^SP500TR"); zz = z.reindex(r.index).shift(1)   # 用 m+1 月尾已知嘅 z，持有 m+2 月
    ok = (r.index >= START) & zz.notna() & r.notna(); R, Z = r[ok], zz[ok]
    b, t = nwslope(R, Z); pre, post = R.index < PUB, R.index >= PUB; bA, tA = nwslope(R[pre], Z[pre]); bB, tB = nwslope(R[post], Z[post])
    w = np.where(Z > 0, 1.5, 0.5); w = pd.Series(w, index=R.index); X = w * R - TC * w.diff().abs().fillna(0)
    al, tal = HC.nw(np.column_stack([np.ones(len(X)), R.values]), X.values, lag=3)
    l3, l12 = R.index >= "2023-11-01", R.index >= "2025-11-01"
    cross = {}
    for nm, tk in (("DAX", "^GDAXI"), ("日經", "^N225")):
        ro = mret(tk); zo = z.reindex(ro.index).shift(1); okk = (ro.index >= START) & zo.notna() & ro.notna(); cross[nm] = nwslope(ro[okk], zo[okk])
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = bA > 0 and bB > 0 and bB >= 0.8 * bA; c4 = X[l3].sum() >= R[l3].sum() - 0.03 and X[l12].sum() >= R[l12].sum() - 0.03; c5 = all(v[0] > 0 for v in cross.values())
    ok_ = c1 and c2 and c3 and c4 and c5
    out = ["# #11057：假設 R58 經濟政策不確定性高 → 之後股市回報較高", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED USEPUINDXM；z＝ln(EPU) 對之前 60 個月；m 月數據 m+1 月尾先用、預測 m+2 月；標普總回報；{R.index[0]:%Y-%m}–{R.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下月回報） | NW t |", "|---|---|---|",
           f"| **全期** | {pc(b)} | {t:+.2f} |", f"| 發表前（–2015-06） | {pc(bA)} | {tA:+.2f} |", f"| 發表後（2015-07 起） | {pc(bB)} | {tB:+.2f} |"]
    out += [f"| {k} | {pc(v[0])} | {v[1]:+.2f} |" for k, v in cross.items()]
    out += ["", f"- 交易關（z > 0 持 1.5 倍、否則 0.5 倍）：alpha 年化 {pc(al[0] * 12)}（t {tal[0]:+.2f}）；最近 3 年 {pc(X[l3].sum())}（1 倍 {pc(R[l3].sum())}）；最近 12 個月 {pc(X[l12].sum())}（1 倍 {pc(R[l12].sum())}）",
            f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 發表前後：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) DAX、日經：{'✓' if c5 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok_ else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
