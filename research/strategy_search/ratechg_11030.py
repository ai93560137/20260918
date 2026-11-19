"""[IDEAS #11030] 假設 R31：利率差嘅變化預測匯率（息差擴闊嘅貨幣下個月升）。規格同門檻以 IDEAS 預先登記為準（11-17 11:44 UTC），只測一次。
用法：python3 research/strategy_search/ratechg_11030.py → RATECHG_11030.md"""
import datetime as dt
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "RATECHG_11030.md")
MD = os.path.join(HERE, "..", "macro_data")
CCY = {"EUR": ("DEXUSEU", False, "EZ"), "GBP": ("DEXUSUK", False, "GB"), "JPY": ("DEXJPUS", True, "JP"), "CHF": ("DEXSZUS", True, "CH"), "CAD": ("DEXCAUS", True, "CA"),
       "AUD": ("DEXUSAL", False, "AU"), "NZD": ("DEXUSNZ", False, "NZ"), "NOK": ("DEXNOUS", True, "NO"), "SEK": ("DEXSDUS", True, "SE")}
TC = 0.0003


def fx(code, per_usd):
    s = pd.read_csv(os.path.join(MD, f"fred_{code}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); s.index = pd.to_datetime(s.index)
    s = s[s.index <= "2026-10-31"].resample("ME").last(); return 1.0 / s if per_usd else s


def rate(c):
    d = pd.read_csv(os.path.join(MD, f"fred_IR3TIB01{c}M156N.csv")); s = pd.Series(pd.to_numeric(d.iloc[:, 1], errors="coerce").to_numpy(), index=pd.to_datetime(d.iloc[:, 0])).dropna()
    return s.resample("ME").last()


def sh(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(12)) if len(x) > 12 and x.std() > 0 else float("nan")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 12 else float("nan")


def build(lag):
    idx = pd.date_range("1998-06-30", "2026-10-31", freq="ME"); us = rate("US").reindex(idx).ffill(limit=2)
    V = pd.DataFrame({k: fx(v[0], v[1]).reindex(idx) for k, v in CCY.items()})
    D = pd.DataFrame({k: rate(v[2]).reindex(idx).ffill(limit=2) for k, v in CCY.items()}).sub(us, axis=0)
    S = (D - D.shift(3)).shift(lag); Dl = D.shift(lag); R = V.pct_change()
    return S, Dl, R


def xs(lag=1, carry=True):
    S, Dl, R = build(lag); W = pd.DataFrame(0.0, index=S.index, columns=S.columns)
    for d in S.index:
        m = S.loc[d].dropna()
        if len(m) < 6:
            W.loc[d] = np.nan; continue
        W.loc[d, m.nlargest(3).index] = 1 / 3; W.loc[d, m.nsmallest(3).index] = -1 / 3
    tot = R + (Dl / 1200 if carry else 0)
    x = (W * tot).sum(axis=1, min_count=1) - TC * W.diff().abs().sum(axis=1)
    x = x[W.notna().all(axis=1)]; return x[(x.index >= "1999-01-31") & (x.index <= "2026-10-31")].dropna()


def tsv(lag=1):
    S, Dl, R = build(lag); W = np.sign(S) / S.notna().sum(axis=1).values[:, None]
    x = (W * (R + Dl / 1200)).sum(axis=1, min_count=1) - TC * W.diff().abs().sum(axis=1)
    return x[(x.index >= "1999-01-31") & (x.index <= "2026-10-31")].dropna()


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    X = xs(); a, b = X[X.index < "2013-01-01"], X[X.index >= "2013-01-01"]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    T1, L2, SP = tsv(), xs(lag=2), xs(carry=False)
    c1 = sh(X) >= 0.5 and ts(X) >= 2.5; c2 = sh(a) > 0.3 and sh(b) > 0.3 and sh(b) >= 0.8 * sh(a); c3 = l3.sum() > 0 and l12.sum() > 0
    c4 = sh(T1) > 0 and sh(L2) > 0; c5 = SP.mean() > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11030：假設 R31 利率差嘅變化預測匯率", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；9 種貨幣對美元；訊號＝3 個月息差嘅 3 個月變化；買最高 3 個、沽最低 3 個；回報＝匯價＋息差÷12，扣換手 0.03%；1999-01–2026-10；只讀研究，只測一次", "",
           "| 版本 | 月數 | 年化 | Sharpe | t | 前半 Sharpe | 後半 Sharpe | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|---|---|---|"]
    for lab, x in (("**主：橫截面（買 3 沽 3）**", X), ("時間序列版（各自按正負）", T1), ("訊號延遲多一個月", L2), ("只計匯價變動（唔計息差）", SP)):
        xa, xb = x[x.index < "2013-01-01"], x[x.index >= "2013-01-01"]
        out.append(f"| {lab} | {len(x)} | {pc(x.mean() * 12)} | {sh(x):+.2f} | {ts(x):+.2f} | {sh(xa):+.2f} | {sh(xb):+.2f} | {pc(x[x.index >= '2023-11-01'].sum())} | {pc(x[x.index >= '2025-11-01'].sum())} |")
    out += ["", f"- (1) Sharpe ≥ 0.5、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 時間序列版同延遲版 Sharpe > 0：{'✓' if c4 else '✗'}；(5) 只計匯價 > 0：{'✓' if c5 else '✗'}",
            "- 按年：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
