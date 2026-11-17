"""[IDEAS #11069] 假設 R70：油價上個月升 → 下個月股市偏弱（Driesprong–Jacobsen–Maat 2008 發表後樣本外）。規格同門檻以 IDEAS 預先登記為準（11-17 13:04 UTC），只測一次。
用法：python3 research/strategy_search/oilstock_11069.py → OILSTOCK_11069.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "OILSTOCK_11069.md")
START, END, TC, PUB = "1988-01-01", "2026-10-31", 0.0002, "2008-07-01"
IDX = {"標普": "^SP500TR", "DAX": "^GDAXI", "日經": "^N225", "恒指": "^HSI"}


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    o = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_DCOILWTICO.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); o.index = pd.to_datetime(o.index)
    o = o[(o > 0) & (o.index <= END)].resample("ME").last(); O = np.log(o / o.shift(1))
    R = pd.DataFrame({k: PM.series(tk)[lambda s: s.index <= END].resample("ME").last().pct_change(fill_method=None) for k, tk in IDX.items()})
    Ol = O.reindex(R.index).shift(1); ok = (R.index >= START) & Ol.notna(); R, Ol = R[ok], Ol[ok]; EW = R.mean(axis=1)
    def sl(y, x):
        m = y.notna() & x.notna(); b, t = HC.nw(np.column_stack([np.ones(int(m.sum())), x[m].values]), y[m].values, lag=3); return float(b[1]), float(t[1])
    b, t = sl(EW, Ol); pre, post = EW.index < PUB, EW.index >= PUB; ba, ta = sl(EW[pre], Ol[pre]); bb, tb = sl(EW[post], Ol[post]); each = {k: sl(R[k], Ol) for k in IDX}
    pos = (Ol <= 0).astype(float); X = pos * EW - TC * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), EW.values]), X.values, lag=3)
    l3 = X.index >= "2023-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), EW[l3].values]), X[l3].values, lag=3)
    c1 = b < 0 and t <= -2.5; c2 = al[0] > 0; c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = a3[0] > 0; c5 = sum(v[0] < 0 for v in each.values()) >= 3
    ok_ = c1 and c2 and c3 and c4 and c5
    out = ["# #11069：假設 R70 油價上個月升 → 下個月股市偏弱", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；O＝WTI 月度對數回報；四個指數（標普總回報、DAX、日經、恒指）等權；{EW.index[0]:%Y-%m}–{EW.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（O 每 1 單位） | NW t |", "|---|---|---|",
           f"| **等權全期** | {b:+.3f} | {t:+.2f} |", f"| 發表前（–2008-06） | {ba:+.3f} | {ta:+.2f} |", f"| 發表後（2008-07 起） | {bb:+.3f} | {tb:+.2f} |"]
    out += [f"| {k} | {v[0]:+.3f} | {v[1]:+.2f} |" for k, v in each.items()]
    out += ["", f"- 交易關（油價升就空倉）：持倉月佔 {100 * pos.mean():.0f}%；alpha 年化 {pc(al[0] * 12)}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0] * 12)}（t {t3[0]:+.2f}）",
            f"- (1) 斜率 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) ≥ 3 個指數：{'✓' if c5 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok_ else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
