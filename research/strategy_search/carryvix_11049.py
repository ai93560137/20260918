"""[IDEAS #11049] 假設 R50：外匯套息加 VIX 風險開關。規格同門檻以 IDEAS 預先登記為準（11-17 12:28 UTC），只測一次。
用法：python3 research/strategy_search/carryvix_11049.py → CARRYVIX_11049.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fx3f_11044 as F3     # noqa: E402  weights()
import fxvalue_11043 as FV  # noqa: E402  panel()
import ratechg_11030 as RC  # noqa: E402  sh、ts

OUT = os.path.join(HERE, "CARRYVIX_11049.md")
START, END, TC, SPLIT = "1990-02-01", "2026-10-31", 0.0003, "2008-01-01"


def fred(s):
    y = pd.read_csv(os.path.join(HERE, "..", "macro_data", f"fred_{s}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); y.index = pd.to_datetime(y.index)
    return y[y.index <= END].resample("ME").last()


def run(V, D, on):
    """on：月尾開關（1＝下個月持有）；回傳淨月回報、未開關嘅套息回報。"""
    W = F3.weights(D).reindex(V.index); W = W.mul(on.reindex(V.index), axis=0)
    R = V.pct_change(fill_method=None); Wl = W.shift(1); tot = R.fillna(0) + D.shift(1).fillna(0) / 1200
    x = (Wl * tot).sum(axis=1) - TC * Wl.diff().abs().sum(axis=1); x = x[Wl.notna().all(axis=1)]
    return x[(x.index >= START) & (x.index <= END)]


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    V, D = FV.panel(); vix = fred("VIXCLS"); v3 = fred("VXVCLS"); sh, ts = RC.sh, RC.ts
    on = (vix < vix.shift(1).rolling(12).mean()).astype(float).where(vix.shift(1).rolling(12).count() == 12)
    one = pd.Series(1.0, index=V.index)
    X = run(V, D, on); U = run(V, D, one); U = U[U.index.isin(X.index)]
    on2 = (vix / v3 < 1).astype(float).where(v3.notna()); X2 = run(V, D, on2); X2 = X2[X2.index >= "2008-01-01"]
    offm = on.shift(1).reindex(U.index) == 0; off = U[offm]
    a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    c1 = sh(X) >= 0.5 and ts(X) >= 2.5; c2 = sh(a) > 0.3 and sh(b) > 0.3 and sh(b) >= 0.8 * sh(a); c3 = l3.sum() > 0 and l12.sum() > 0
    c4 = sh(X) >= sh(U) + 0.1; c5 = off.mean() < 0; c6 = sh(X2) > 0; ok = c1 and c2 and c3 and c4 and c5 and c6
    out = ["# #11049：假設 R50 外匯套息加 VIX 風險開關", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；9 種貨幣對美元，套息買 3 沽 3；月尾 VIX < 之前 12 個月平均先持有；扣換手 0.03%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；持倉月佔 {100 * on.shift(1).reindex(X.index).mean():.0f}%；只讀研究，只測一次", "",
           "| 版本 | 月數 | 年化 | Sharpe | t | 前半 Sharpe | 後半 Sharpe | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|---|---|---|"]
    for lab, x in (("**有 VIX 開關**", X), ("冇開關（套息本身）", U), ("開關改 VIX÷VIX3M < 1（2008 起）", X2)):
        xa, xb = x[x.index < SPLIT], x[x.index >= SPLIT]
        out.append(f"| {lab} | {len(x)} | {pc(x.mean() * 12)} | {sh(x):+.2f} | {ts(x):+.2f} | {sh(xa):+.2f} | {sh(xb):+.2f} | {pc(x[x.index >= '2023-11-01'].sum())} | {pc(x[x.index >= '2025-11-01'].sum())} |")
    out += ["", f"- 開關「關」嘅 {len(off)} 個月，套息平均 {pc(off.mean())}；「開」嘅月份 {pc(U[~offm].mean())}",
            f"- (1) Sharpe ≥ 0.5、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 好過冇開關 0.1：{'✓' if c4 else '✗'}；(5) 關嘅月份套息蝕：{'✓' if c5 else '✗'}；(6) VIX3M 開關：{'✓' if c6 else '✗'}",
            "- 按年：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
