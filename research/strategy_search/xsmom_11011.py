"""[IDEAS #11011] 假設 R12：跨資產橫截面動量（12−1 月，買最強三分一、沽最弱三分一）。規格同門檻以 IDEAS 預先登記為準（11-16 22:15 UTC），只測一次。
用法：python3 research/strategy_search/xsmom_11011.py → XSMOM_11011.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402

OUT = os.path.join(HERE, "XSMOM_11011.md")
MD = os.path.join(HERE, "..", "macro_data")
COST = 0.0005
EQ = ["^GSPC", "^NDX", "^HSI", "^N225", "^GDAXI", "^FTSE", "^STOXX50E", "^AXJO", "^KS11", "^TWII", "^BSESN", "^BVSP"]
CM = ["stooq:xauusd", "stooq:xagusd", "PL=F", "PA=F", "CL=F", "BZ=F", "NG=F", "HG=F", "ZC=F", "ZS=F", "ZW=F", "KC=F", "SB=F"]
FX = {"EUR": ("DEXUSEU", False), "JPY": ("DEXJPUS", True), "GBP": ("DEXUSUK", False), "CHF": ("DEXSZUS", True), "AUD": ("DEXUSAL", False),
      "NZD": ("DEXUSNZ", False), "CAD": ("DEXCAUS", True), "NOK": ("DEXNOUS", True), "SEK": ("DEXSDUS", True)}


def monthly(tk):
    t, c = DR.load(tk)
    if t is None:
        return None
    s = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s")); s = s[~s.index.duplicated()].sort_index()
    return s.resample("ME").last()


def fx_monthly(code, per_usd):
    s = pd.read_csv(os.path.join(MD, f"fred_{code}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna()
    s.index = pd.to_datetime(s.index); s = s.resample("ME").last()
    return 1.0 / s if per_usd else s      # 外幣對美元價值（升＝外幣強）


def xs(P):
    R = P.pct_change(); R = R.where(R.abs() < 0.5)      # 剔換月極端跳價
    mom = P.shift(1) / P.shift(12) - 1                   # t−12 → t−1
    w = pd.DataFrame(0.0, index=R.index, columns=R.columns)
    for d in R.index:
        m = mom.loc[d].dropna()
        if len(m) < 6:
            continue
        k = len(m) // 3; top, bot = m.nlargest(k).index, m.nsmallest(k).index
        w.loc[d, top] = 1.0 / k; w.loc[d, bot] = -1.0 / k
    gross = (w * R.fillna(0)).sum(axis=1); turn = w.diff().abs().sum(axis=1).fillna(0)
    net = gross - COST * turn
    vol = net.rolling(36, min_periods=24).std().shift(1) * np.sqrt(12)
    vol = vol.where(vol > 1e-6)   # 早期未有持倉時波幅＝0，避免除零
    return (net * (0.10 / vol)).dropna(), w


def sh(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(12)) if len(x) > 12 else float("nan")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 12 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    P_eq = pd.DataFrame({k: monthly(k) for k in EQ}); P_cm = pd.DataFrame({k: monthly(k) for k in CM})
    P_fx = pd.DataFrame({k: fx_monthly(*v) for k, v in FX.items()})
    res = {}
    for n, P in (("股指", P_eq), ("商品", P_cm), ("外匯", P_fx)):
        P = P[(P.index >= "1999-01-01") & (P.index <= "2026-10-31")]; r, _ = xs(P); res[n] = r[r.index >= "2001-01-01"]
    C = pd.DataFrame(res).dropna(how="all"); comb = C.mean(axis=1, skipna=True)
    a, b = comb[comb.index < "2014-01-01"], comb[comb.index >= "2014-01-01"]
    l3, l12 = comb[comb.index >= "2023-11-01"], comb[comb.index >= "2025-11-01"]
    c1 = sh(comb) >= 0.5 and ts(comb) >= 2.5; c2 = sh(b) >= 0.8 * sh(a) and sh(b) > 0.3
    c3 = sum(C[k].mean() > 0 for k in C) >= 2; c4 = l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4
    out = ["# #11011：假設 R12 跨資產橫截面動量（12−1 月，三分一多空）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；月尾收市；股指 {P_eq.shape[1]}、商品 {P_cm.shape[1]}（Yahoo 連續期貨，月回報絕對值 ≥ 50% 當換月跳價剔走）、外匯 {P_fx.shape[1]}（FRED）；每類波幅調到 10% 再等權；扣每單位換手 0.05%；只讀研究，只測一次", "",
           "| 組合 | 月數 | 月平均 | t | 年化 Sharpe | 前半 2001–2013 Sharpe | 後半 2014–2026 Sharpe | 最近 3 年合計 | 最近 12 個月合計 |", "|---|---|---|---|---|---|---|---|---|"]
    for n, x in list(C.items()) + [("**合併**", comb)]:
        x = x.dropna(); xa, xb = x[x.index < "2014-01-01"], x[x.index >= "2014-01-01"]
        out.append(f"| {n} | {len(x)} | {pc(x.mean())} | {ts(x):+.2f} | {sh(x):+.2f} | {sh(xa):+.2f} | {sh(xb):+.2f} | {pc(x[x.index >= '2023-11-01'].sum())} | {pc(x[x.index >= '2025-11-01'].sum())} |")
    out += ["", f"- (1) Sharpe ≥ 0.5、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 後半 ≥ 前半 0.8 而且 > 0.3：{'✓' if c2 else '✗'}；(3) ≥ 2 類為正：{'✓' if c3 else '✗'}；(4) 最近 3 年／12 個月：{'✓' if c4 else '✗'}",
            "- 按年合併：" + "、".join(f"{y} {pc(g.sum())}" for y, g in comb.groupby(comb.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
