"""[IDEAS #11120] 波幅壓縮突破（#11119 規則）搬去 M1／M5／M15／M30／H4。規格同門檻以 IDEAS #11120 預先登記為準，每個時框只測一次。
用法：python3 research/strategy_search/tfsq_11120.py → TFSQ_11120.md"""
import datetime as dt
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]; os.environ["WIN"] = "10"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1sq_11119 as S      # noqa: E402
import rerun_3y as R        # noqa: E402

OUT = os.path.join(HERE, "TFSQ_11120.md")
TFS = (("M1", 60), ("M5", 300), ("M15", 900), ("M30", 1800), ("H4", 14400))


def bars(d, sec):
    t = np.asarray(d["t"]).astype(np.int64); o, h, l, c = (np.asarray(d[x], float) for x in "ohlc")
    if sec == 60:
        return {"t": t, "o": o, "h": h, "l": l, "c": c}
    k = t // sec; st = np.r_[0, np.nonzero(np.diff(k))[0] + 1]; en = np.r_[st[1:], len(k)]
    return {"t": k[st] * sec, "o": o[st], "h": np.maximum.reduceat(h, st), "l": np.minimum.reduceat(l, st), "c": c[en - 1]}


def run_tf(sets, sec, seed):
    rng = np.random.default_rng(seed); rows = []
    for d in sets:
        b = bars(d, sec); tr = S.sim(b); lo_i = max(np.searchsorted(b["t"], pd.Timestamp("2016-11-01").timestamp()), S.LOOK)
        for te, sg, r, risk, j in tr:
            idx = rng.integers(lo_i, len(b["t"]) - S.HOLD - 1, S.NDRAW)
            rows.append((te, sg, r, float(np.mean([S.rand_r(b, int(k), sg, risk) for k in idx]))))
    D = pd.DataFrame(rows, columns=["t", "sg", "act", "rnd"]).sort_values("t"); D.index = pd.to_datetime(D.t, unit="s"); D["exc"] = D.act - D.rnd
    return D


def main():
    sets = R._sets(); res = {}
    for nm, sec in TFS:
        res[nm] = run_tf(sets, sec, 11120 + sec); print(nm, len(res[nm]), flush=True)
    from scipy.stats import t as T
    L = ["# #11120：波幅壓縮突破跨時框（XAUUSD）", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；規則同 #11119（全部按根計：ATR 24、分位 500 根 20%、區間 24 根、SL 中線、24 根到期、成本 0.5 美元、風險 < 0.5 美元唔做）；隨機同方向對照每筆 {S.NDRAW} 次", "",
         "| 時框 | 窗口 | 筆數 | 每筆 R | t | 前半／後半 | 最近 12 個月 ΣR | 最近 3 年 ΣR | 做多／做空每筆 | 超額每筆 | 超額 t |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    ver = {}
    for nm, _ in TFS:
        D = res[nm]
        for wl, w0 in (("10 年（主判）", "2016-11-01"), ("3 年", "2023-11-01")):
            x = D[D.index >= w0]
            if len(x) < 3:
                L.append(f"| {nm} | {wl} | {len(x)} | — | — | — | — | — | — | — | — |"); continue
            mid = x.index[len(x) // 2]; a, b_ = x.act[x.index < mid].mean(), x.act[x.index >= mid].mean()
            l12, l3 = x.act[x.index >= "2025-11-01"].sum(), x.act[x.index >= "2023-11-01"].sum(); t1, t2 = S.tt(x.act), S.tt(x.exc)
            L.append(f"| {nm} | {wl} | {len(x):,} | {x.act.mean():+.3f} | {t1:+.2f} | {a:+.3f}／{b_:+.3f} | {l12:+.1f} | {l3:+.1f} | {x.act[x.sg > 0].mean():+.3f}／{x.act[x.sg < 0].mean():+.3f} | {x.exc.mean():+.3f} | {t2:+.2f} |")
            if wl.startswith("10"):
                g1 = x.act.mean() > 0 and t1 >= 2.5 and np.sign(a) == np.sign(b_) and l12 > 0 and l3 > 0 and len(x) >= 300
                g2 = x.exc.mean() > 0 and t2 >= 2.5; ver[nm] = (g1, g2, float(T.sf(t1, len(x) - 1)))
    ps = [v[2] for v in ver.values()]; order = np.argsort(ps); holm = {}
    names = list(ver); stop = False
    for j, i in enumerate(order):
        holm[names[i]] = (not stop) and ps[i] <= 0.05 / (len(ps) - j); stop = stop or not holm[names[i]]
    L += ["", "## 判決（預先登記，10 年；只報數字，揀唔揀由使用者決定）", ""]
    for nm in ver:
        g1, g2, p = ver[nm]
        L.append(f"- {nm}：規則 8 數字門檻 {'✓' if g1 else '✗'}；隨機對照 {'✓' if g2 else '✗'}；Holm（5 個時框）{'✓' if holm[nm] else '✗'} → **{'🟢 候選' if g1 and g2 else '❌ 唔過'}**")
    L += ["", "- 參考：H1＝#11119（10 年 801 筆 +0.020R，t 0.31，超額 t 1.01）；D1＝#1113（10 年 55 筆 +0.516R，t 2.80，超額 t 2.77）", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
