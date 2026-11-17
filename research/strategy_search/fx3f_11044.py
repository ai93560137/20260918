"""[IDEAS #11044] 假設 R45：外匯三因子組合——價值＋動量＋套息等權。規格同門檻以 IDEAS 預先登記為準（11-17 12:27 UTC），只測一次。
用法：python3 research/strategy_search/fx3f_11044.py → FX3F_11044.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fxvalue_11043 as FV  # noqa: E402
import ratechg_11030 as RC  # noqa: E402

OUT = os.path.join(HERE, "FX3F_11044.md")
START, END, TC, SPLIT = FV.START, FV.END, 0.0003, FV.SPLIT


def weights(sig, cheap=False):
    W = pd.DataFrame(np.nan, index=sig.index, columns=sig.columns)
    for t in sig.index:
        m = sig.loc[t].dropna()
        if len(m) < 6:
            continue
        w = pd.Series(0.0, index=sig.columns); lo, hi = m.nsmallest(3).index, m.nlargest(3).index
        w[lo if cheap else hi] = 1 / 3; w[hi if cheap else lo] = -1 / 3; W.loc[t] = w
    return W


def run(Ws, V, D):
    W = sum(w.fillna(0) for w in Ws) / len(Ws); valid = pd.concat([w.notna().all(axis=1) for w in Ws], axis=1).all(axis=1)
    R = V.pct_change(fill_method=None); Wl = W.shift(1); tot = R.fillna(0) + D.shift(1).fillna(0) / 1200
    x = (Wl * tot).sum(axis=1) - TC * Wl.diff().abs().sum(axis=1); x = x[valid.shift(1, fill_value=False)]
    return x[(x.index >= START) & (x.index <= END)]


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    V, D = FV.panel(); sh, ts = RC.sh, RC.ts
    WV = weights(V / V.shift(60) - 1, cheap=True); WM = weights(V.shift(1) / V.shift(12) - 1); WC = weights(D)
    X = run([WV, WM, WC], V, D); legs = {"價值": run([WV], V, D), "動量": run([WM], V, D), "套息": run([WC], V, D)}
    drop = {"剔走價值": run([WM, WC], V, D), "剔走動量": run([WV, WC], V, D), "剔走套息": run([WV, WM], V, D)}
    a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    c1 = sh(X) >= 0.5 and ts(X) >= 2.5; c2 = sh(a) > 0.3 and sh(b) > 0.3 and sh(b) >= 0.8 * sh(a); c3 = l3.sum() > 0 and l12.sum() > 0
    c4 = sh(X) > max(sh(v) for v in legs.values()); c5 = all(sh(v) > 0.3 for v in drop.values()); ok = c1 and c2 and c3 and c4 and c5
    C = pd.DataFrame(legs).dropna().corr()
    out = ["# #11044：假設 R45 外匯三因子組合（價值＋動量＋套息）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；9 種貨幣對美元；三條腿各 1/3；回報＝匯價＋息差÷12；扣換手 0.03%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 版本 | 月數 | 年化 | Sharpe | t | 前半 Sharpe | 後半 Sharpe | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|---|---|---|"]
    for lab, x in [("**組合**", X)] + list(legs.items()) + list(drop.items()):
        xa, xb = x[x.index < SPLIT], x[x.index >= SPLIT]
        out.append(f"| {lab} | {len(x)} | {pc(x.mean() * 12)} | {sh(x):+.2f} | {ts(x):+.2f} | {sh(xa):+.2f} | {sh(xb):+.2f} | {pc(x[x.index >= '2023-11-01'].sum())} | {pc(x[x.index >= '2025-11-01'].sum())} |")
    out += ["", "- 腿之間相關：價值–動量 {:+.2f}、價值–套息 {:+.2f}、動量–套息 {:+.2f}".format(C.loc["價值", "動量"], C.loc["價值", "套息"], C.loc["動量", "套息"]),
            f"- (1) Sharpe ≥ 0.5、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 好過最好單腿：{'✓' if c4 else '✗'}；(5) 剔任何一腿 > 0.3：{'✓' if c5 else '✗'}",
            "- 按年：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
