"""[IDEAS #11066] 假設 R67：AAII 牛熊差極度樂觀 → 之後 4 週美股偏弱（逆向，發表後樣本外）。規格同門檻以 IDEAS 預先登記為準（11-17 13:00 UTC），只測一次。
數據：AAII sentiment.xls（版權屬 AAII，LibreOffice 轉 CSV，只放本機 AAII_CSV，唔入 repo）；Yahoo 日線（premia_1453.series 完整歷史）。
用法：AAII_CSV=<本機 sentiment.csv> python3 research/strategy_search/aaii_11066.py → AAII_11066.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "AAII_11066.md")
AAII = os.environ.get("AAII_CSV", "/tmp/aaii_sentiment.csv")
START, END, TC, PUB = "1988-07-01", "2026-10-31", 0.0002, "2001-01-01"


def survey():
    d = pd.read_csv(AAII, skiprows=4, header=None, usecols=[0, 1, 3], names=["date", "bull", "bear"])
    d["date"] = pd.to_datetime(d.date, format="%m/%d/%Y", errors="coerce"); d = d.dropna()
    for c in ("bull", "bear"):
        d[c] = d[c].astype(str).str.rstrip("%").astype(float)
    s = (d.set_index("date").bull - d.set_index("date").bear).sort_index(); s = s[~s.index.duplicated()]
    return ((s - s.rolling(52).mean().shift(1)) / s.rolling(52).std().shift(1)).dropna()


def fwd(px, z, weeks, step):
    px = px[px.index <= END].dropna(); rows = []
    for d in z.index[::step]:
        if d < pd.Timestamp(START):
            continue
        e = d + pd.Timedelta(weeks=weeks)
        if e > pd.Timestamp(END):
            continue
        p0, p1 = px.asof(d), px.asof(e)
        if np.isfinite(p0) and np.isfinite(p1):
            rows.append((d, float(z[d]), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d")


def slope(W):
    X = np.column_stack([np.ones(len(W)), W.z.values]); b = np.linalg.lstsq(X, W.r.values, rcond=None)[0]; e = W.r.values - X @ b
    se = np.sqrt(e.var(ddof=2) / ((W.z - W.z.mean()) ** 2).sum()); return float(b[1]), float(b[1] / se)


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    z = survey(); sp = PM.series("^SP500TR"); rut = PM.series("^RUT")
    W = fwd(sp, z, 4, 4); b, t = slope(W); A, B = W[W.index < PUB], W[W.index >= PUB]; ba, ta = slope(A); bb, tb = slope(B); br, tr = slope(fwd(rut, z, 4, 4))
    w1 = fwd(sp, z, 1, 1); pos = (w1.z < 1).astype(float); X = pos * w1.r - TC * pos.diff().abs().fillna(0)
    al, tal = HC.nw(np.column_stack([np.ones(len(X)), w1.r.values]), X.values, lag=4); l3 = X.index >= "2023-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), w1.r[l3].values]), X[l3].values, lag=4)
    c1 = b < 0 and t <= -2.5; c2 = al[0] > 0; c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = a3[0] > 0; c5 = br < 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11066：假設 R67 AAII 牛熊差極度樂觀 → 之後 4 週美股偏弱", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；AAII 每週調查（本機，唔入 repo）；z＝牛 − 熊 對之前 52 週；每 4 週抽一次 {len(W)} 個樣本（{W.index[0]:%Y-%m}–{W.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，之後 4 週） | t |", "|---|---|---|",
           f"| **標普全期** | {pc(b)} | {t:+.2f} |", f"| 發表前（–2000） | {pc(ba)} | {ta:+.2f} |", f"| 發表後（2001 起） | {pc(bb)} | {tb:+.2f} |", f"| 羅素 2000 | {pc(br)} | {tr:+.2f} |", "",
           f"- 交易關（z ≥ 1 下一週空倉）：空倉週佔 {100 * (1 - pos.mean()):.0f}%；alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0])}（t {t3[0]:+.2f}）",
           f"- (1) 斜率 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) 羅素：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
