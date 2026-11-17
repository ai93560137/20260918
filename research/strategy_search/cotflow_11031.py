"""[IDEAS #11031] 假設 R32：投機盤一週加倉嘅市場，下週回吐（期貨持倉每週變動做反向）。規格同門檻以 IDEAS 預先登記為準（11-17 11:47 UTC），只測一次。
用法：python3 research/strategy_search/cotflow_11031.py → COTFLOW_11031.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd_1558 as CW  # noqa: E402

OUT = os.path.join(HERE, "COTFLOW_11031.md")
START, END, TV, COST = "1993-01-01", "2026-10-31", 0.10, 0.0005
COMM = ("金屬", "能源＋農產品")


def sh(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(52)) if len(x) > 26 and x.std() > 0 else float("nan")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 26 and x.std() > 0 else float("nan")


def panel(delay):
    """回傳 Q（報告日為索引）、R（入場日 = 報告日+delay 起第一個交易日 → 再 7 日後第一個交易日）、風險倍數 L、類別。"""
    C = CW.cot(); Q, R, L, cls = {}, {}, {}, {}
    for name, (codes, src, c) in CW.M.items():
        s = CW.price(src)
        if s is None:
            continue
        s = s[s > 0].sort_index(); s = s[s.index <= END]; net = None
        for code in codes:
            x = C[C.code == code].drop_duplicates("date").set_index("date").net.sort_index(); net = x if net is None else pd.concat([net, x[~x.index.isin(net.index)]]).sort_index()
        net = net.dropna(); net = net[(net.index >= START) & (net.index <= END)]
        q = net.diff().where(pd.Series(net.index, index=net.index).diff().dt.days.between(5, 9))
        vol = s.pct_change().rolling(60).std() * np.sqrt(252); idx = s.index.values; r, lev = {}, {}
        for t in q.dropna().index:
            i = np.searchsorted(idx, np.datetime64(t + pd.Timedelta(days=delay))); j = np.searchsorted(idx, np.datetime64(t + pd.Timedelta(days=delay + 7)))
            if j >= len(idx) or i == j or (idx[i] - np.datetime64(t + pd.Timedelta(days=delay))) > np.timedelta64(4, "D") or (idx[j] - idx[i]) > np.timedelta64(11, "D"):
                continue
            v = vol.iloc[i]
            if not np.isfinite(v) or v <= 0:
                continue
            r[t] = s.iloc[j] / s.iloc[i] - 1; lev[t] = min(TV / v, 5.0)
        Q[name] = q; R[name] = pd.Series(r); L[name] = pd.Series(lev); cls[name] = c
    Q, R, L = pd.DataFrame(Q), pd.DataFrame(R), pd.DataFrame(L); ix = R.index.intersection(Q.index)
    return Q.reindex(ix), R.reindex(ix), L.reindex(ix), cls


def strat(Q, R, L, cols, minn=9):
    Q, R, L = Q[cols].where(R[cols].notna()), R[cols], L[cols]; W = pd.DataFrame(0.0, index=Q.index, columns=cols); ok = []
    for t in Q.index:
        m = Q.loc[t].dropna()
        if len(m) < minn:
            continue
        k = len(m) // 3; rk = m.rank(method="first"); lo, hi = rk[rk <= k].index, rk[rk > len(m) - k].index
        W.loc[t, lo] = L.loc[t, lo] / k; W.loc[t, hi] = -L.loc[t, hi] / k; ok.append(t)
    x = (W * R.fillna(0)).sum(axis=1) - COST * W.diff().abs().sum(axis=1).fillna(W.abs().sum(axis=1))
    return x.loc[ok]


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    Q, R, L, cls = panel(6); cols = list(Q.columns)
    X = strat(Q, R, L, cols); h = len(X) // 2; a, b = X.iloc[:h], X.iloc[h:]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    cm = [k for k in cols if cls[k] in COMM]; fn = [k for k in cols if cls[k] in ("外匯", "股指＋債")]
    XC, XF = strat(Q, R, L, cm, 6), strat(Q, R, L, fn, 6)
    Q2, R2, L2, _ = panel(13); X2 = strat(Q2, R2, L2, cols)
    c1 = sh(X) >= 0.5 and ts(X) >= 2.5; c2 = sh(a) > 0.3 and sh(b) > 0.3 and sh(b) >= 0.8 * sh(a); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = sh(XC) > 0 and sh(XF) > 0; c5 = sh(X2) > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11031：假設 R32 投機盤一週加倉嘅市場，下週回吐（期貨持倉每週變動做反向）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；CFTC 傳統格式每週持倉、{len(cols)} 個市場；訊號＝非商業淨持倉÷未平倉合約嘅一週變動；星期一收市入、揸一週；沽最高三分一、買最低三分一，每個市場調到年化 10% 風險；扣換手 0.05%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 版本 | 週數 | 年化 | Sharpe | t | 前半 Sharpe | 後半 Sharpe | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|---|---|---|"]
    for lab, x in (("**主：24 個市場**", X), (f"只做商品（{len(cm)}）", XC), (f"只做金融（{len(fn)}）", XF), ("遲一週入場", X2)):
        hh = len(x) // 2
        out.append(f"| {lab} | {len(x)} | {pc(x.mean() * 52)} | {sh(x):+.2f} | {ts(x):+.2f} | {sh(x.iloc[:hh]):+.2f} | {sh(x.iloc[hh:]):+.2f} | {pc(x[x.index >= '2023-11-01'].sum())} | {pc(x[x.index >= '2025-11-01'].sum())} |")
    out += ["", f"- (1) Sharpe ≥ 0.5、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 商品同金融各自 > 0：{'✓' if c4 else '✗'}；(5) 遲一週 > 0：{'✓' if c5 else '✗'}",
            "- 按年：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
