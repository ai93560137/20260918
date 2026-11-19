"""[IDEAS #11113] #1474 標普短期回調買入對隨機入場。規格以 IDEAS #11113 預先登記為準（11-19 03:52 UTC），只測一次。
規則同 fund_1474.dip（另外記入場日）；隨機：同窗口、同持倉日數做多，300 次。
用法：python3 research/strategy_search/rand_1474.py → RAND_1474.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fund_1474 as Q   # noqa: E402

OUT = os.path.join(HERE, "RAND_1474.md")
NDRAW, SWAP, END = 300, 0.078, pd.Timestamp("2026-11-01")


def trades(c):
    s200, s5, r = c.rolling(200).mean(), c.rolling(5).mean(), Q.rsi2(c); v = c.to_numpy(); out = []; i = 200; n = len(c)
    while i < n - 1:
        if v[i] > s200.iloc[i] and r.iloc[i] < 10:
            j = i + 1
            while j < n - 1 and j - i < 10 and not v[j] > s5.iloc[j]:
                j += 1
            out.append((i, j)); i = j
        else:
            i += 1
    return out


def net(c, i, j):
    v = c.to_numpy(); return v[j] / v[i] - 1 - Q.COST - SWAP * (c.index[j] - c.index[i]).days / 365


def main():
    c = Q.px("^GSPC"); tr = trades(c); rng = np.random.default_rng(11113)
    out = ["# #11113：#1474 標普短期回調買入對隨機入場", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；^GSPC 日線；來回 0.04%＋隔夜息 7.8%／年；隨機同窗口、同持倉日數做多 {NDRAW} 次", "",
           "| 窗口 | 次數 | 實際每次 | 隨機每次 | 跑贏隨機百分位 | 超額每次 | 超額 t | 判 |", "|---|---|---|---|---|---|---|---|"]
    verdict = []
    for lab, w0 in (("近 3 年（2023-11 起）", "2023-11-01"), ("近 5 年（2021-11 起）", "2021-11-01")):
        T = [(i, j) for i, j in tr if pd.Timestamp(w0) <= c.index[j] < END]; act = np.array([net(c, i, j) for i, j in T]); hold = np.array([j - i for i, j in T])
        pool = np.where((c.index >= pd.Timestamp(w0)) & (c.index < END))[0]; R = np.empty((NDRAW, len(T)))
        for k in range(NDRAW):
            for m, hd in enumerate(hold):
                i = int(rng.choice(pool[pool + hd < len(c)][: -hd or None])); R[k, m] = net(c, i, i + hd)
        exc = act - R.mean(axis=0); tx = float(exc.mean() / exc.std(ddof=1) * np.sqrt(len(exc))); pct = float((R.mean(axis=1) < act.mean()).mean() * 100)
        verdict.append(tx >= 2.5 and exc.mean() > 0)
        out.append(f"| {lab} | {len(T)} | {100 * act.mean():+.3f}% | {100 * R.mean():+.3f}% | {pct:.0f} | {100 * exc.mean():+.3f}% | {tx:+.2f} | {'🟢 有入場技巧' if verdict[-1] else '冇技巧證據'} |")
    out += ["", f"## 判決（預先登記：兩個窗口超額 t 都 ≥ 2.5）：{'🟢 有入場技巧（觀察級）' if all(verdict) else '❌ 主要係升市 beta'}", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
