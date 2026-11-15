"""[IDEAS #1674] 假設 H87：內地長假期，美國上市澳門賭場股有冇偏強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/macau_1674.py → MACAU_1674.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR  # noqa: E402
import premia_1453 as PM    # noqa: E402

OUT = os.path.join(HERE, "MACAU_1674.md")
COST = 0.0005


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 15 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh = PM.series("000001.SS"); R = pd.DataFrame({tk: HR.yahoo_ohlcv(tk).c.pct_change() for tk in ("LVS", "WYNN", "MLCO", "SPY")}); R = R[(R.index >= "2005-01-01") & (R.index <= "2026-10-31") & (R.index.dayofweek < 5)].dropna(subset=["SPY"])
    raw = R[["LVS", "WYNN", "MLCO"]].mean(axis=1); raw = raw[raw.abs() < 0.4]; X = (raw - R.SPY).dropna(); c = pd.Series(~X.index.isin(sh.index), index=X.index); first = c & ~c.shift(1, fill_value=False); pre = pd.Series(False, index=X.index)
    for k in np.where(first.values)[0]:
        pre.iloc[max(0, k - 5):k] = True
    pre &= ~c
    out = ["# #1674：假設 H87 內地長假期，美國上市澳門賭場股", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；LVS、WYNN、MLCO 等權；X＝等權日回報 − SPY；休市日＝上證冇開市而美股開市嘅平日；只讀研究", "",
           "| 期間 | 休市日數 | 休市日 X（t） | 其他日子 X | 差距（Welch t） | 休市日原始回報（t） | 休市前 5 日 X（t） |", "|---|---|---|---|---|---|---|"]
    D = {}
    for lab, lo, hi in (("2005–2026", "2005", "2027"), ("2005–2015", "2005", "2016"), ("2016–2026", "2016", "2027"), ("最近 5 年", "2021-11", "2027")):
        m = (X.index >= lo) & (X.index < hi); a, b = X[m & c], X[m & ~c]; D[lab] = a.mean() - b.mean()
        out.append(f"| {lab} | {len(a)} | {pc(a.mean())}（{ts(a):+.2f}） | {pc(b.mean())} | {pc(a.mean() - b.mean())}（{welch(a, b):+.2f}） | {pc(raw.reindex(X.index)[m & c].mean())}（{ts(raw.reindex(X.index)[m & c]):+.2f}） | {pc(X[m & pre].mean())}（{ts(X[m & pre]):+.2f}） |")
    sup = welch(X[c], X[~c]) >= 3 and D["2005–2015"] > 0 and D["2016–2026"] > 0; keep = D["2016–2026"] >= 0.75 * D["2005–2015"]; n = X[c] - COST; n5 = n[n.index >= "2021-11-01"]; mon = sup and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0
    out += ["", "- 個別：" + "、".join(f"{tk} 休市日 {pc((R[tk] - R.SPY)[c.reindex(R.index, fill_value=False)].mean())}" for tk in ("LVS", "WYNN", "MLCO")),
            f"- 支持 {'✓' if sup else '✗'}；冇減弱 {'✓' if keep else '✗'}；賺錢 {'✓' if mon else '✗'}（扣成本 {pc(n.mean())}，t {ts(n):+.2f}）", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('❌ 證偽' if D['2005–2026'] <= 0 else '❌ 冇發現／未能判斷')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
