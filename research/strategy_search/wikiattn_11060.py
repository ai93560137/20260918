"""[IDEAS #11060] 假設 R61：維基「Bitcoin」頁一週瀏覽量異常高 → 下一週比特幣偏弱。規格同門檻以 IDEAS 預先登記為準（11-17 12:45 UTC），只測一次。
數據：wikimedia.org 公開 pageviews API（CC0）→ research/macro_data/wikipedia_pageviews_daily.csv；Yahoo 日線。
用法：python3 research/strategy_search/wikiattn_11060.py → WIKIATTN_11060.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402
import hkctrl_1661 as HC     # noqa: E402

OUT = os.path.join(HERE, "WIKIATTN_11060.md")
CSV = os.path.join(HERE, "..", "macro_data", "wikipedia_pageviews_daily.csv")
COST, SPLIT, END = 0.0012, "2021-01-01", "2026-10-26"


def weekly(col, tk):
    v = pd.read_csv(CSV, parse_dates=["date"]).set_index("date")[col].astype(float)
    if v.notna().sum() < 400:
        return None
    t, c = DR.load(tk); px = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize()); px = px[~px.index.duplicated()].sort_index()
    rows, hist = [], []
    for m in pd.date_range("2015-07-06", END, freq="W-MON"):
        w = v[(v.index >= m - pd.Timedelta(days=7)) & (v.index < m)]
        if len(w) < 7 or w.isna().any():
            continue
        s = float(w.sum()); prev = [h for d_, h in hist if d_ >= m - pd.Timedelta(weeks=52)]; hist.append((m, s))
        if len(prev) < 50:
            continue
        A = np.log(s) - np.log(np.median(prev)); p0, p1 = px.asof(m), px.asof(m + pd.Timedelta(days=7))
        if np.isnan(p0) or np.isnan(p1):
            continue
        rows.append((m, A, p1 / p0 - 1))
    W = pd.DataFrame(rows, columns=["d", "A", "r"]).set_index("d"); W["hi"] = [float((W.A.iloc[max(0, i - 52):i] < W.A.iloc[i]).mean() >= 0.8) if i >= 52 else np.nan for i in range(len(W))]
    return W


def slope(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.A.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    B = weekly("Bitcoin", "BTC-USD"); B = B[B.index >= "2016-07-01"]; E = weekly("Ethereum", "ETH-USD")
    b, t = slope(B); A_, B_ = B[B.index < SPLIT], B[B.index >= SPLIT]; ba, ta = slope(A_); bb, tb = slope(B_)
    T = B.dropna(subset=["hi"]); pos = 1 - T.hi; X = pos * T.r - COST * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), T.r.values]), X.values, lag=4)
    l3, l12 = T.index >= "2023-11-01", T.index >= "2025-11-01"
    be, te = slope(E[E.index >= "2016-07-01"]) if E is not None else (float("nan"), float("nan"))
    c1 = b < 0 and t <= -2.5; c2 = al[0] > 0; c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = X[l3].sum() >= T.r[l3].sum() - 0.05 and X[l12].sum() >= T.r[l12].sum() - 0.05
    c5 = E is not None and be < 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11060：假設 R61 維基「Bitcoin」頁瀏覽量異常高 → 下一週比特幣", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；英文維基真人瀏覽量（CC0）；A＝ln(7 日合計) − ln(之前 52 週中位數)；{len(B)} 週（{B.index[0]:%Y-%m}–{B.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（A 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **BTC 全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2020） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2021 起） | {pc(bb)} | {tb:+.2f} |",
           f"| ETH（跨市場） | {pc(be) if E is not None else '冇數據（維基 API 回 429 限速，冇強行重試）'} | {te:+.2f} |", "",
           f"- BTC 下一週：A 高（≥ 80 百分位）之後 {pc(T.r[T.hi == 1].mean())}（{int(T.hi.sum())} 週）、其餘 {pc(T.r[T.hi == 0].mean())}",
           f"- 交易關（A 高就空倉）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 {pc(X[l3].sum())}（持有 {pc(T.r[l3].sum())}）；最近 12 個月 {pc(X[l12].sum())}（持有 {pc(T.r[l12].sum())}）",
           f"- (1) 斜率 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) ETH：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
