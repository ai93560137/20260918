"""[IDEAS #1724] 假設 H137：比特幣每月期權到期（每月最後一個星期五 08:00 UTC）前後。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/btcopex_1724.py → BTCOPEX_1724.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FU   # noqa: E402

OUT = os.path.join(HERE, "BTCOPEX_1724.md"); COST = 0.0006


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    s, _ = FU.load("BTCUSD"); s = s[(s.index >= "2019-12-25") & (s.index <= "2026-10-31")]; cum = s.cumsum()
    fr = pd.date_range("2020-01-01", "2026-10-31", freq="W-FRI", tz="UTC") + pd.Timedelta(hours=8)

    def win(t0, t1):
        a, b = cum.index.searchsorted(t0), cum.index.searchsorted(t1)
        return float(cum.iloc[b - 1] - cum.iloc[a - 1]) if 0 < a < b <= len(cum) and (cum.index[a] - t0) < pd.Timedelta(hours=3) else np.nan
    D = pd.DataFrame({"pre": [win(f - pd.Timedelta(hours=24), f) for f in fr], "post": [win(f, f + pd.Timedelta(hours=24)) for f in fr]}, index=fr).dropna(); D["x"] = D.post - D.pre
    last = pd.Series(D.index, index=D.index).groupby([D.index.year, D.index.month]).transform("max") == D.index; E, O = D[last.values], D[~last.values]; q = E.index.month.isin([3, 6, 9, 12])
    a, b = E.x[E.index < "2023-01-01"], E.x[E.index >= "2023-01-01"]; w = (E.x.mean() - O.x.mean()) / np.sqrt(E.x.var() / len(E) + O.x.var() / len(O)); pnl = E.x - 2 * COST
    l3, l12 = pnl[pnl.index >= "2023-11-01"], pnl[pnl.index >= "2025-11-01"]
    ok = E.x.mean() > 0 and ts(E.x) >= 3 and a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.75 * a.mean() and w >= 2 and l3.sum() > 0 and l12.sum() > 0
    out = ["# #1724：假設 H137 比特幣每月期權到期（最後一個星期五 08:00 UTC）前後", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；BTCUSD Dukascopy 每小時；2020-01–2026-10；只讀研究", "",
           "| | 前 24 小時（t） | 後 24 小時（t） | 後 − 前（t，次數） |", "|---|---|---|---|",
           f"| **到期星期五（主）** | {pc(E.pre.mean())}（{ts(E.pre):+.2f}） | {pc(E.post.mean())}（{ts(E.post):+.2f}） | {pc(E.x.mean())}（{ts(E.x):+.2f}，{len(E)}） |",
           f"| 其他星期五 | {pc(O.pre.mean())}（{ts(O.pre):+.2f}） | {pc(O.post.mean())}（{ts(O.post):+.2f}） | {pc(O.x.mean())}（{ts(O.x):+.2f}，{len(O)}） |",
           f"| 季尾到期（只報） | {pc(E.pre[q].mean())} | {pc(E.post[q].mean())} | {pc(E.x[q].mean())}（{ts(E.x[q]):+.2f}，{int(q.sum())}） |",
           "", f"- 前半 2020–2022 {pc(a.mean())}（t {ts(a):+.2f}）；後半 2023–2026 {pc(b.mean())}（t {ts(b):+.2f}）；同其他星期五差距 t {w:+.2f}",
           f"- 策略扣成本：每次 {pc(pnl.mean())}；最近 3 年合計 {pc(l3.sum())}、最近 12 個月 {pc(l12.sum())}", f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
