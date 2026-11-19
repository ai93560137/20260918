"""[IDEAS #11083] 假設 R84：TGA 兩週大增 → 之後一週美元偏強。規格同門檻以 IDEAS 預先登記為準（11-17 16:43 UTC），只測一次。
用法：python3 research/strategy_search/tgausd_11083.py → TGAUSD_11083.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402

OUT = os.path.join(HERE, "TGAUSD_11083.md")
MD = os.path.join(HERE, "..", "macro_data")
START, END, TC, SPLIT = "2006-03-01", "2026-10-31", 0.0002, "2016-01-01"


def fred(n):
    y = pd.read_csv(os.path.join(MD, f"fred_{n}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); y.index = pd.to_datetime(y.index); return y[y > 0]


def weekly(px):
    g = fred("WDTGAL"); G = np.log(g) - np.log(g.shift(2)); z = (G - G.rolling(156).mean().shift(1)) / G.rolling(156).std().shift(1); z.index = z.index + pd.Timedelta(days=1)   # 週三數、週四公佈
    px = px[px.index <= END]; rows = []
    for f in pd.date_range(START, END, freq="W-FRI"):
        zz = z[z.index <= f].dropna()
        if not len(zz) or (f - zz.index[-1]).days > 8:
            continue
        p0, p1 = px.asof(f), px.asof(f + pd.Timedelta(days=7))
        if f + pd.Timedelta(days=7) <= pd.Timestamp(END) and np.isfinite(p0) and np.isfinite(p1):
            rows.append((f, float(zz.iloc[-1]), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d")


def sl(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    D = weekly(fred("DTWEXBGS")); E = weekly(fred("DEXUSEU"))
    b, t = sl(D); ba, ta = sl(D[D.index < SPLIT]); bb, tb = sl(D[D.index >= SPLIT]); be, te = sl(E)
    T = (-np.sign(E.z) * E.r - TC)[E.z != 0]; tt = float(T.mean() / T.std(ddof=1) * np.sqrt(len(T))); l3 = T[T.index >= "2023-11-01"]
    c1 = b > 0 and t >= 2.5; c2 = T.mean() > 0 and tt >= 2.0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = l3.sum() > 0; c5 = be < 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11083：假設 R84 TGA 兩週大增 → 之後一週美元偏強", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED WDTGAL；G＝2 週對數變動；z 對之前 156 週；{len(D)} 週（{D.index[0]:%Y-%m}–{D.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **美元指數全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2015） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2016 起） | {pc(bb)} | {tb:+.2f} |", f"| EURUSD（應該負） | {pc(be)} | {te:+.2f} |", "",
           f"- 交易關（EURUSD 反向，扣 0.02%）：{len(T)} 次，每次淨 {pc(T.mean())}（t {tt:+.2f}）；最近 3 年 {pc(l3.sum())}",
           f"- (1) 斜率 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 交易關：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) EURUSD：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
