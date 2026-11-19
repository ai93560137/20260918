"""[IDEAS #11035] 假設 R36：VIX 期貨升水時沽波幅 ETF（VIXY）。規格同門檻以 IDEAS 預先登記為準（11-17 11:56 UTC），只測一次。
用法：python3 research/strategy_search/vixcarry_11035.py → VIXCARRY_11035.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H    # noqa: E402  Yahoo 日線
import hkctrl_1661 as HC  # noqa: E402  nw

OUT = os.path.join(HERE, "VIXCARRY_11035.md")
START, END, TC, BORROW, SPLIT = "2011-02-01", "2026-10-31", 0.0005, 0.05, "2019-01-01"


def data():
    f = lambda tk: H.fetch(tk)[0]  # noqa: E731
    d = pd.concat([f("VIXY").rename("y"), f("^VIX").rename("v"), f("^VIX3M").rename("v3"), f("SPY").rename("spy")], axis=1).dropna()
    d = d[d.index <= END]; d["ry"] = d.y.pct_change(); d["rs"] = d.spy.pct_change(); d["ratio"] = d.v / d.v3; return d.dropna()


def strat(d, thr=1.0, always=False):
    pos = pd.Series(1.0, index=d.index) if always else (d.ratio < thr).astype(float).shift(1).fillna(0)   # 1＝沽空 VIXY
    x = pos * (-d.ry - BORROW / 252) - TC * pos.diff().abs().fillna(0); return x[x.index >= START], pos[pos.index >= START]


def sh(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(252)) if len(x) > 60 and x.std() > 0 else float("nan")


def mdd(x):
    eq = (1 + x).cumprod(); return float((eq / eq.cummax() - 1).min())


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    d = data(); X, pos = strat(d); a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    XA, _ = strat(d, always=True); X95, _ = strat(d, 0.95)
    rs = d.rs.reindex(X.index).values; bb, tt = HC.nw(np.column_stack([np.ones(len(X)), rs]), X.values)
    c1 = sh(X) >= 0.5; c2 = bb[0] > 0 and tt[0] >= 2.5; c3 = sh(a) > 0.3 and sh(b) > 0.3 and sh(b) >= 0.8 * sh(a); c4 = l3.sum() > 0 and l12.sum() > 0; c5 = sh(X) > sh(XA); c6 = sh(X95) > 0.3
    ok = c1 and c2 and c3 and c4 and c5 and c6
    out = ["# #11035：假設 R36 VIX 期貨升水時沽波幅 ETF（VIXY）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；收市 VIX÷VIX3M < 1 → 翌日沽空 VIXY（一倍名義），否則空倉；轉倉 0.05%、借貨費年率 5%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；持倉日佔 {100 * pos.mean():.0f}%；只讀研究，只測一次", "",
           "| 版本 | 日數 | 年化（算術） | Sharpe | 最大回撤 | 最差單日 | 複利總回報 |", "|---|---|---|---|---|---|---|"]
    for lab, x in (("**主：升水先沽**", X), ("前半（–2018）", a), ("後半（2019 起）", b), ("最近 3 年", l3), ("最近 12 個月", l12), ("長期沽空（唔理訊號）", XA), ("門檻 0.95", X95)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean() * 252)} | {sh(x):+.2f} | {pc(mdd(x))} | {pc(x.min())} | {pc((1 + x).prod() - 1)} |")
    out += ["", f"- 對 SPY 迴歸：alpha 年化 {pc(bb[0] * 252)}（t {tt[0]:+.2f}）、beta {bb[1]:+.2f}",
            f"- (1) Sharpe ≥ 0.5：{'✓' if c1 else '✗'}；(2) alpha t ≥ 2.5：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 最近 3 年／12 個月：{'✓' if c4 else '✗'}；(5) 好過長期沽空：{'✓' if c5 else '✗'}；(6) 門檻 0.95：{'✓' if c6 else '✗'}",
            "- 按年（日回報合計）：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
