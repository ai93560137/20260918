"""[IDEAS #11117] #1113 低波幅 20 日突破（真倉 lvbrk）對隨機同方向入場。規格以 IDEAS #11117 預先登記為準，只測一次。
用法：python3 research/strategy_search/rand_1113.py → RAND_1113.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]; os.environ["WIN"] = "10"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1_lab3 as L3        # noqa: E402
import h1_lab7 as H7        # noqa: E402
import rerun_3y as R        # noqa: E402

OUT = os.path.join(HERE, "RAND_1113.md")
NDRAW, COST = 300, 0.5
REC = []


def trade_break_rec(g, s, e, hi, lo, sl_fn, tp_mult, allow):
    """同 h1_lab3.trade_break（tp_mult＝None 情況），另外記風險距離同最長持有到期。"""
    o, h, l, c, t = g["o"], g["h"], g["l"], g["c"], g["t"]
    for j in range(s, e):
        if not allow(j):
            continue
        up, dn = h[j] >= hi, l[j] <= lo
        if not (up or dn):
            continue
        sg = 1 if up else -1
        en = max(hi, o[j]) if sg > 0 else min(lo, o[j]); sl = sl_fn(sg); risk = (en - sl) * sg
        if risk <= L3.MIN_RISK:
            return None
        ex = None
        if (l[j] <= sl) if sg > 0 else (h[j] >= sl):
            ex = sl
        else:
            for k in range(j + 1, e):
                if (l[k] <= sl) if sg > 0 else (h[k] >= sl):
                    ex = sl; break
        if ex is None:
            ex = c[e - 1]
        r = (sg * (ex - en) - COST) / risk; REC.append((int(t[j]), sg, r, risk, int(t[e - 1]) - int(t[j])))
        return (int(t[j]), sg, r)
    return None


def rand_trade(t, h, l, c, i, sg, risk, horizon):
    en = c[i]; sl = en - sg * risk; j1 = np.searchsorted(t, t[i] + horizon, side="right")
    hh, ll = h[i + 1:j1], l[i + 1:j1]
    hit = np.nonzero(ll <= sl)[0] if sg > 0 else np.nonzero(hh >= sl)[0]
    ex = sl if len(hit) else c[max(i, j1 - 1)]
    return (sg * (ex - en) - COST) / risk


def main():
    L3.trade_break = trade_break_rec
    sets = R._sets(); rows = []
    for d in sets:
        REC.clear(); H7.r1113(d); t = np.asarray(d["t"]).astype(np.int64); h, l, c = (np.asarray(d[k], float) for k in "hlc")
        rows += [(q, t, h, l, c) for q in list(REC)]
    rng = np.random.default_rng(11117); out_rows = []
    for (te, sg, r, risk, hor), t, h, l, c in rows:
        if te < pd.Timestamp("2016-11-01").timestamp():
            continue
        lo_i, hi_i = np.searchsorted(t, pd.Timestamp("2016-11-01").timestamp()), np.searchsorted(t, t[-1] - hor)
        idx = rng.integers(lo_i, max(lo_i + 1, hi_i), NDRAW)
        rr = np.array([rand_trade(t, h, l, c, int(i), sg, risk, hor) for i in idx])
        out_rows.append((te, sg, r, rr.mean()))
    D = pd.DataFrame(out_rows, columns=["t", "sg", "act", "rnd"]); D["exc"] = D.act - D.rnd; D.index = pd.to_datetime(D.t, unit="s")
    L = ["# #11117：#1113 低波幅 20 日突破（真倉 lvbrk）對隨機同方向入場", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；XAUUSD Dukascopy M1（≤2022）＋MT5 M1（2023+）；每筆隨機 {NDRAW} 次：同方向、同風險距離止蝕、同最長持有、同成本 0.5 美元", "",
         "| 窗口 | 組 | 筆數 | 實際每筆 R | 隨機每筆 R | 超額每筆 R | 超額 t | 判 |", "|---|---|---|---|---|---|---|---|"]
    verdict = None
    for wl, w0 in (("10 年（主判）", "2016-11-01"), ("5 年", "2021-11-01"), ("3 年", "2023-11-01")):
        Dw = D[D.index >= w0]
        for gl, m in (("合計", Dw.sg != 0), ("做多", Dw.sg > 0), ("做空", Dw.sg < 0)):
            x = Dw[m]; n = len(x)
            tx = float(x.exc.mean() / x.exc.std(ddof=1) * np.sqrt(n)) if n > 2 else float("nan")
            ok = n > 2 and x.exc.mean() > 0 and tx >= 2.5
            if wl.startswith("10") and gl == "合計":
                verdict = ok
            L.append(f"| {wl} | {gl} | {n} | {x.act.mean():+.3f} | {x.rnd.mean():+.3f} | {x.exc.mean():+.3f} | {tx:+.2f} | {'🟢 有擇時技巧' if ok else '冇證據'} |")
    L += ["", f"## 判決（預先登記，10 年合計）：{'🟢 有擇時技巧（白皮書可以用）' if verdict else '❌ 冇擇時技巧證據 → 只可以當趨勢 beta 實作'}", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
