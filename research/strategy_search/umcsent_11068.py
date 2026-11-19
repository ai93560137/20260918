"""[IDEAS #11068] 假設 R69：消費者信心高 → 之後一個月細價股偏弱（Lemmon & Portniaguina 2006 發表後樣本外）。規格同門檻以 IDEAS 預先登記為準（11-17 13:04 UTC），只測一次。
數據：FRED UMCSENT（版權屬密歇根大學 → 只放本機 LOCAL_DATA_DIR，唔入 repo）；Yahoo 日線（premia_1453.series）。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/umcsent_11068.py → UMCSENT_11068.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "UMCSENT_11068.md")
LOCAL = os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data")
START, END, TC, PUB = "1990-01-01", "2026-10-31", 0.0002, "2007-01-01"


def zsig():
    u = pd.read_csv(os.path.join(LOCAL, "fred_UMCSENT.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); u.index = pd.to_datetime(u.index) + pd.offsets.MonthEnd(0)
    z = (u - u.rolling(60).mean().shift(1)) / u.rolling(60).std().shift(1); return z.shift(1)   # m 月數據 m+1 月尾先用


def mret(tk):
    s = PM.series(tk); s = s[s.index <= END]; return s.resample("ME").last().pct_change(fill_method=None)


def nwslope(r, z):
    zz = z.reindex(r.index).shift(1); ok = (r.index >= START) & zz.notna() & r.notna(); b, t = HC.nw(np.column_stack([np.ones(int(ok.sum())), zz[ok].values]), r[ok].values, lag=3)
    return float(b[1]), float(t[1]), r[ok], zz[ok]


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    z = zsig(); rr = mret("^RUT"); b, t, R, Z = nwslope(rr, z)
    pre, post = R.index < PUB, R.index >= PUB
    def sub(m):
        bb, tt = HC.nw(np.column_stack([np.ones(int(m.sum())), Z[m].values]), R[m].values, lag=3); return float(bb[1]), float(tt[1])
    ba, ta = sub(pre); bb, tb = sub(post); bs, tsp, _, _ = nwslope(mret("^SP500TR"), z)
    pos = (Z < 1).astype(float); X = pos * R - TC * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), R.values]), X.values, lag=3)
    l3 = X.index >= "2023-11-01"
    c1 = b < 0 and t <= -2.5; c2 = al[0] > 0; c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = X[l3].sum() >= R[l3].sum() - 0.03; c5 = bs < 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11068：假設 R69 消費者信心高 → 之後一個月細價股偏弱", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED UMCSENT（本機，唔入 repo）；z 對之前 60 個月；m 月數據 m+1 月尾先用、預測 m+2 月；{R.index[0]:%Y-%m}–{R.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下月回報） | NW t |", "|---|---|---|",
           f"| **羅素 2000 全期** | {pc(b)} | {t:+.2f} |", f"| 發表前（–2006） | {pc(ba)} | {ta:+.2f} |", f"| 發表後（2007 起） | {pc(bb)} | {tb:+.2f} |", f"| 標普 | {pc(bs)} | {tsp:+.2f} |", "",
           f"- 交易關（z ≥ 1 空倉）：空倉月佔 {100 * (1 - pos.mean()):.0f}%；alpha 年化 {pc(al[0] * 12)}（t {tal[0]:+.2f}）；最近 3 年 策略 {pc(X[l3].sum())}、持有 {pc(R[l3].sum())}",
           f"- (1) 斜率 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) 標普：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
