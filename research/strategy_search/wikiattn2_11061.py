"""[IDEAS #11061] 假設 R62：加密貨幣注意力延續——5 隻未睇過嘅幣做樣本外。規格同門檻以 IDEAS 預先登記為準（11-17 12:47 UTC），只測一次。
數據：wikimedia.org pageviews（CC0；暫存 JSON → research/macro_data/wikipedia_pageviews_alt.csv）；Yahoo 日線。
用法：WP_DIR=<暫存 JSON 目錄> python3 research/strategy_search/wikiattn2_11061.py → WIKIATTN2_11061.md"""
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402
import hkctrl_1661 as HC     # noqa: E402

OUT = os.path.join(HERE, "WIKIATTN2_11061.md")
CSV = os.path.join(HERE, "..", "macro_data", "wikipedia_pageviews_alt.csv")
WP = os.environ.get("WP_DIR", "/tmp")
COINS = {"Dogecoin": "DOGE-USD", "Litecoin": "LTC-USD", "Monero": "XMR-USD", "Cardano_blockchain_platform": "ADA-USD", "XRP_Ledger": "XRP-USD"}
COST, SPLIT, END = 0.0012, "2021-01-01", "2026-10-26"


def build_csv():
    rows = {}
    for a in COINS:
        for x in json.load(open(os.path.join(WP, f"wp_{a}.json")))["items"]:
            rows.setdefault(x["timestamp"][:8], {})[a] = x["views"]
    df = pd.DataFrame.from_dict(rows, orient="index").sort_index(); df.index = pd.to_datetime(df.index); df.index.name = "date"; df.to_csv(CSV)


def weekly(col, tk):
    v = pd.read_csv(CSV, parse_dates=["date"]).set_index("date")[col].astype(float)
    t, c = DR.load(tk); px = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize()); px = px[~px.index.duplicated()].sort_index()
    rows, hist = [], []
    for m in pd.date_range("2015-07-06", END, freq="W-MON"):
        w = v[(v.index >= m - pd.Timedelta(days=7)) & (v.index < m)]
        if len(w) < 7 or w.isna().any() or w.sum() <= 0:
            continue
        s = float(w.sum()); prev = [h for d_, h in hist if d_ >= m - pd.Timedelta(weeks=52)]; hist.append((m, s))
        if len(prev) < 50:
            continue
        p0, p1, p2 = px.asof(m), px.asof(m + pd.Timedelta(days=7)), px.asof(m + pd.Timedelta(days=14))
        if np.isnan(p0) or np.isnan(p1) or m < px.index[0] + pd.Timedelta(days=7):
            continue
        rows.append((m, np.log(s) - np.log(np.median(prev)), p1 / p0 - 1, p2 / p1 - 1 if np.isfinite(p2) else np.nan))
    W = pd.DataFrame(rows, columns=["d", "A", "r", "r_next"]).set_index("d")
    W["hi"] = [float((W.A.iloc[max(0, i - 52):i] < W.A.iloc[i]).mean() >= 0.8) if i >= 52 else np.nan for i in range(len(W))]
    return W[W.index >= "2016-07-01"]


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    if not os.path.exists(CSV):
        build_csv()
    P = {k: weekly(k, tk) for k, tk in COINS.items()}
    POS = pd.DataFrame({k: w.hi for k, w in P.items()}); R = pd.DataFrame({k: w.r for k, w in P.items()}); RN = pd.DataFrame({k: w.r_next for k, w in P.items()})
    avail = R.notna() & POS.notna(); n = avail.sum(axis=1); keep = n >= 1
    pos = POS.where(avail, 0); X = ((pos * R.fillna(0)).sum(axis=1) / n.where(n > 0) - COST * (pos.diff().abs().sum(axis=1) / n.where(n > 0))).where(keep).dropna()
    H_ = (R.where(avail).sum(axis=1) / n.where(n > 0)).reindex(X.index)
    XL = ((pos.shift(1).fillna(0) * R.fillna(0)).sum(axis=1) / n.where(n > 0)).reindex(X.index)
    def alpha(x, h):
        ok = x.notna() & h.notna(); b, t = HC.nw(np.column_stack([np.ones(int(ok.sum())), h[ok].values]), x[ok].values, lag=4); return float(b[0]), float(t[0])
    a, t = alpha(X, H_); A, B = X.index < SPLIT, X.index >= SPLIT; aA, tA = alpha(X[A], H_[A]); aB, tB = alpha(X[B], H_[B])
    l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"; a3, t3 = alpha(X[l3], H_[l3]); aL, tL = alpha(XL, H_)
    sl = {}
    for k, w in P.items():
        b_, t_ = HC.nw(np.column_stack([np.ones(len(w)), w.A.values]), w.r.values, lag=4); sl[k] = (float(b_[1]), float(t_[1]), len(w))
    c1 = a > 0 and t >= 2.5; c2 = sum(v[0] > 0 for v in sl.values()) >= 4; c3 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c4 = a3 > 0 and X[l12].sum() > 0; c5 = aL > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11061：假設 R62 加密貨幣注意力延續（5 隻未睇過嘅幣，樣本外）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；英文維基真人瀏覽量（CC0）；A 定義同 #11060；每隻幣 A ≥ 自己 52 週第 80 百分位就持有一週；5 隻等權；扣 0.12%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 檢驗 | alpha 每週 | t |", "|---|---|---|",
           f"| **組合全期** | {pc(a)} | {t:+.2f} |", f"| 前半（–2020） | {pc(aA)} | {tA:+.2f} |", f"| 後半（2021 起） | {pc(aB)} | {tB:+.2f} |", f"| 最近 3 年 | {pc(a3)} | {t3:+.2f} |", f"| 遲一週入場 | {pc(aL)} | {tL:+.2f} |", "",
           "| 幣 | 週數 | 斜率（下週回報對 A） | t |", "|---|---|---|---|"]
    out += [f"| {k} | {v[2]} | {pc(v[0])} | {v[1]:+.2f} |" for k, v in sl.items()]
    out += ["", f"- 最近 12 個月組合淨回報 {pc(X[l12].sum())}（5 隻等權持有 {pc(H_[l12].sum())}）",
            f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) ≥ 4 隻斜率 > 0：{'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) 遲一週：{'✓' if c5 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
