"""[IDEAS #11067] 假設 R68：VVIX 相對 VIX 偏高 → 之後 4 週標普偏強。規格同門檻以 IDEAS 預先登記為準（11-17 13:02 UTC），只測一次。
用法：python3 research/strategy_search/vvix_11067.py → VVIX_11067.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H     # noqa: E402  ^VVIX／^VIX 2007 起已夠
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "VVIX_11067.md")
START, END, TC, SPLIT = "2008-01-01", "2026-10-31", 0.0002, "2017-01-01"


def zser():
    vv, _ = H.fetch("^VVIX"); v, _ = H.fetch("^VIX"); q = np.log(vv / v).dropna(); return ((q - q.rolling(252).mean()) / q.rolling(252).std()).dropna()


def fwd(px, z, weeks, step):
    px = px[px.index <= END].dropna(); fr = pd.date_range(START, END, freq="W-FRI")[::step]; rows = []
    for f in fr:
        zz = z[z.index <= f]
        if not len(zz) or (f - zz.index[-1]).days > 4:
            continue
        e = f + pd.Timedelta(weeks=weeks); p0, p1 = px.asof(f), px.asof(e)
        if e <= pd.Timestamp(END) and np.isfinite(p0) and np.isfinite(p1):
            rows.append((f, float(zz.iloc[-1]), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d")


def slope(W):
    X = np.column_stack([np.ones(len(W)), W.z.values]); b = np.linalg.lstsq(X, W.r.values, rcond=None)[0]; e = W.r.values - X @ b
    se = np.sqrt(e.var(ddof=2) / ((W.z - W.z.mean()) ** 2).sum()); return float(b[1]), float(b[1] / se)


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    z = zser(); sp = PM.series("^SP500TR"); W = fwd(sp, z, 4, 4); b, t = slope(W); A, B = W[W.index < SPLIT], W[W.index >= SPLIT]; ba, ta = slope(A); bb, tb = slope(B)
    bn, tn = slope(fwd(PM.series("^NDX"), z, 4, 4)); w1 = fwd(sp, z, 1, 1); wt = np.where(w1.z >= 0, 1.5, 0.5); wt = pd.Series(wt, index=w1.index)
    X = wt * w1.r - TC * wt.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), w1.r.values]), X.values, lag=4)
    l3 = X.index >= "2023-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), w1.r[l3].values]), X[l3].values, lag=4)
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = a3[0] > 0; c5 = bn > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11067：假設 R68 VVIX 相對 VIX 偏高 → 之後 4 週標普偏強", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Q＝ln(VVIX÷VIX)；z 對之前 252 日；每 4 週抽一次 {len(W)} 個樣本（{W.index[0]:%Y-%m}–{W.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，之後 4 週） | t |", "|---|---|---|",
           f"| **標普全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2016） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2017 起） | {pc(bb)} | {tb:+.2f} |", f"| 納指 100 | {pc(bn)} | {tn:+.2f} |", "",
           f"- 交易關（z ≥ 0 持 1.5 倍、否則 0.5 倍）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0])}（t {t3[0]:+.2f}）",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) 納指：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
