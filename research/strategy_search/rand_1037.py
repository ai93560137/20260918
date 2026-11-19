"""[IDEAS #11110] #1037 Larry Williams 波幅突破對隨機入場（做多／做淡分開）。規格以 IDEAS #11110 預先登記為準（11-18 19:13 UTC），只測一次。
規則同 batch_1037.r1037，另外記出場時間；計法同 rerun_rand.py（#11109）。
用法：python3 research/strategy_search/rand_1037.py → RERUN_RAND_1037.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asia_sweep as A     # noqa: E402
import batch_1037 as B     # noqa: E402

OUT = os.path.join(HERE, "RERUN_RAND_1037.md")
W0, W1 = pd.Timestamp("2023-11-01").timestamp(), pd.Timestamp("2026-11-01").timestamp()
NDRAW, COST = 300, 0.5


def r1037x(d):
    """同 batch_1037.r1037，回傳 (入場 ts, 出場 ts, 方向)。"""
    t, o, h, l, c = d["t"], d["o"], d["h"], d["l"], d["c"]; out, prev = [], None
    for s, e in B.days(t):
        if prev is not None and e - s >= 300:
            op = o[s]; k = 0.5 * prev; hi, lo = op + k, op - k; sg = None
            for j in range(s, e):
                up, dn = h[j] >= hi, l[j] <= lo
                if up and dn:
                    break
                if up or dn:
                    sg = 1 if up else -1; k0 = j; break
            if sg is not None and k > 0.5:
                xt = t[e - 1]
                for j in range(k0, e):
                    if (l[j] <= op) if sg > 0 else (h[j] >= op):
                        xt = t[j]; break
                out.append((int(t[k0]), int(xt), sg))
        prev = h[s:e].max() - l[s:e].min()
    return out


def main():
    d = A.load("mt5", "2023-01-01", "2026-10-30"); t = np.asarray(d["t"]).astype(np.int64); c = np.asarray(d["c"], float); h = np.asarray(d["h"], float); l = np.asarray(d["l"], float)
    k = np.argsort(t); t, c, h, l = t[k], c[k], h[k], l[k]
    day = t // 86400; ud, idx = np.unique(day, return_index=True); en = np.r_[idx[1:], len(t)]
    D = pd.DataFrame({"h": [h[a:b].max() for a, b in zip(idx, en)], "l": [l[a:b].min() for a, b in zip(idx, en)], "c": [c[b - 1] for b in en]}, index=ud)
    atr = pd.concat([D.h - D.l, (D.h - D.c.shift(1)).abs(), (D.l - D.c.shift(1)).abs()], axis=1).max(axis=1).rolling(14).mean().shift(1)
    px = lambda ts: c[np.clip(np.searchsorted(t, ts, side="right") - 1, 0, len(c) - 1)]  # noqa: E731
    at = lambda ts: atr.reindex(np.asarray(ts) // 86400).values  # noqa: E731
    tr = [q for q in r1037x({"t": t, "o": np.asarray(d["o"], float)[k], "h": h, "l": l, "c": c}) if W0 <= q[0] < W1]
    e = np.array([q[0] for q in tr]); x = np.array([q[1] for q in tr]); s = np.array([q[2] for q in tr]); hold = x - e; a = at(e)
    ok = np.isfinite(a) & (a > 0); e, x, s, hold, a = e[ok], x[ok], s[ok], hold[ok], a[ok]
    act = ((px(x) - px(e)) * s - COST) / a; pool = t[(t >= W0) & (t < W1)]; rng = np.random.default_rng(11110); R = np.empty((NDRAW, len(e)))
    for j in range(NDRAW):
        re = np.minimum(rng.choice(pool, size=len(e)), W1 - hold - 60).astype(np.int64); ra = at(re); ra = np.where(np.isfinite(ra) & (ra > 0), ra, a)
        R[j] = ((px(re + hold) - px(re)) * s - COST) / ra
    out = ["# #11110：#1037 Larry Williams 波幅突破對隨機入場", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；窗口 2023-11–2026-10；券商 MT5 XAUUSD 1 分鐘；計法同 #11109（價格變動 × 方向 ÷ D1 ATR14 − 0.5 美元 ÷ ATR）；隨機重抽 {NDRAW} 次", "",
           "| 組 | 筆數 | 實際每筆 | 隨機每筆 | 跑贏隨機百分位 | 超額每筆 | 超額 t | 判 |", "|---|---|---|---|---|---|---|---|"]
    for lab, m in (("**合計**", np.ones(len(e), bool)), ("做多", s > 0), ("做淡", s < 0)):
        A_, Rm = act[m], R[:, m]; exc = A_ - Rm.mean(axis=0); tx = float(exc.mean() / exc.std(ddof=1) * np.sqrt(len(exc))) if len(exc) > 2 else float("nan")
        pct = float((Rm.mean(axis=1) < A_.mean()).mean() * 100); v = "🟢 有入場技巧" if exc.mean() > 0 and tx >= 2.5 else "冇技巧證據"
        out.append(f"| {lab} | {int(m.sum())} | {A_.mean():+.3f} | {Rm.mean():+.3f} | {pct:.0f} | {exc.mean():+.3f} | {tx:+.2f} | {v} |")
    out += ["", "- 註：呢度單位係 ATR（同 #11109），同原腳本「÷ 止蝕距離」嘅 R 唔同。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
