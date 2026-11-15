"""[IDEAS #1596] 假設 H28：EURUSD 倫敦 11–13 點做空——前半樣本（2003-05–2014-12）揀條件，後半樣本（2015-01–2026-10）驗證。
用法：python3 research/strategy_search/eurcond_1596.py discover ｜ validate <條件名>（條件名要同 IDEAS 登記一致）"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "EURCOND_1596.md")
COST = 0.00008


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


def conds():
    w = -FX.window("EURUSD_ALL", (11, 12)); am = FX.window("EURUSD_ALL", (8, 9, 10)).reindex(w.index); day = FX.window("EURUSD_ALL", tuple(range(8, 16))).reindex(w.index)
    rk = pd.Series(w.index, index=w.index).groupby(w.index.to_period("M")).rank(ascending=False) <= 3; vol = w.rolling(20).std().shift(1)
    C = {f"星期{'一二三四五'[d]}": pd.Series(w.index.dayofweek == d, index=w.index) for d in range(5)}
    C["月尾最後3日"] = rk; C["早上升（08–11 點 EURUSD 升）"] = am > 0; C["早上跌"] = am < 0; C["前一日升"] = day.shift(1) > 0; C["前一日跌"] = day.shift(1) < 0
    C["波幅高"] = vol > vol.expanding(250).median(); C["波幅低"] = vol <= vol.expanding(250).median()
    return w, C


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    w, C = conds(); mode = sys.argv[1]
    if mode == "discover":
        x = w[w.index < "2015-01-01"]; out = ["# #1596：假設 H28 EURUSD 中午前做空——條件發現（只用 2003-05–2014-12）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；無條件 {bp(x.mean())} 點子（t {ts(x):+.2f}，{len(x)} 日）；單位：點子", "", "| 條件 | 日數 | 條件內（t） | 條件外 | 差距 Welch t |", "|---|---|---|---|---|"]
        for k, c in C.items():
            c = c.reindex(x.index).fillna(False).astype(bool); a, b = x[c], x[~c]; out.append(f"| {k} | {len(a)} | {bp(a.mean())}（{ts(a):+.2f}） | {bp(b.mean())} | {welch(a, b):+.2f} |")
        open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out)); return
    k = sys.argv[2]; x = w[w.index >= "2015-01-01"]; c = C[k].reindex(x.index).fillna(False).astype(bool); a, b = x[c], x[~c]; tw = welch(a, b)
    net_u = x - COST; net_c = (x - COST).where(c, 0.0); s_u = net_u.mean() / net_u.std() * np.sqrt(252); s_c = net_c.mean() / net_c.std() * np.sqrt(252)
    ok = a.mean() >= 1.5 * x.mean() and tw >= 2 and s_c > s_u
    out = ["", f"## 驗證（2015-01–2026-10）：條件＝{k}", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC", f"- 無條件 {bp(x.mean())} 點子（t {ts(x):+.2f}，{len(x)} 日）；條件內 {bp(a.mean())}（t {ts(a):+.2f}，{len(a)} 日）；條件外 {bp(b.mean())}（t {ts(b):+.2f}）；差距 Welch t {tw:+.2f}",
           f"- 扣 0.008% Sharpe：無條件 {s_u:.2f}；只做條件內 {s_c:.2f}；最近 5 年條件內 {bp(a[a.index >= '2021-11-01'].mean())}（t {ts(a[a.index >= '2021-11-01']):+.2f}）", f"- 判決：**{'✅ 合格（只出影子提案）' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "a").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
