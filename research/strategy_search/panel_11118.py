"""[IDEAS #11118] #1113 低波幅 20 日突破跨市場樣本外（Dukascopy H1 2005-01 → 2022-08）。規格同門檻以 IDEAS #11118 預先登記為準，只測一次。
用法：python3 research/strategy_search/panel_11118.py → PANEL_11118.md"""
import datetime as dt
import math
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore"); sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import fund_1479 as F9       # noqa: E402,F401  (sys.path for gb_rulesim)
import gb_rulesim as gb      # noqa: E402
import h1_lab3 as L3         # noqa: E402
import h1_lab7 as H7         # noqa: E402
import panel_1251 as P       # noqa: E402
import strict_b_1220 as SB   # noqa: E402

OUT = os.path.join(HERE, "PANEL_11118.md")
FX = ["audusd", "eurusd", "gbpusd", "usdjpy", "usdchf", "usdcad", "nzdusd"]
IDX = ["usatechidxusd", "usa500idxusd", "deuidxeur", "gbridxgbp", "jpnidxjpy", "hkgidxhkd", "ausidxaud"]
OIL = ["lightcmdusd", "brentcmdusd"]
T1 = pd.Timestamp("2022-09-01").timestamp()


def load(sym):
    g = gb.Gcs(); rows_all = []; last = None
    for nm in sorted(g.list(f"xau/sig/duka_h1_{sym}/")):
        rows = [r for r in (g.read_json(nm) or []) if r[2] != r[3]]
        if not rows:
            continue
        k = 1.0 if last is None else 10 ** round(math.log10(rows[0][1] / last))
        rows_all += [(int(r[0]), r[1] / k, r[2] / k, r[3] / k, r[4] / k) for r in rows if int(r[0]) < T1]; last = rows[-1][4] / k
    a = np.array(sorted(set(rows_all))); return {"t": a[:, 0].astype(np.int64), "o": a[:, 1], "h": a[:, 2], "l": a[:, 3], "c": a[:, 4]}


def main():
    res = {}
    for s in FX + IDX + OIL:
        d = load(s); med, restore = P.inst_mode(d)
        try:
            res[s] = [(int(a), int(b), float(c)) for a, b, c in H7.r1113(d)]
        finally:
            restore()
        print(s, len(res[s]), flush=True)
    allt = [q for v in res.values() for q in v]
    mon = lambda tr: pd.Series([q[2] for q in tr], index=pd.to_datetime([q[0] for q in tr], unit="s")).groupby(lambda x: x.to_period("M")).sum()  # noqa: E731
    idx = pd.period_range(pd.to_datetime(min(q[0] for q in allt), unit="s").to_period("M"), "2022-08", freq="M")
    M = mon(allt).reindex(idx).fillna(0.0); tt = lambda x: float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))  # noqa: E731
    sums = {s: sum(q[2] for q in v) for s, v in res.items()}; top = max(sums, key=sums.get)
    M2 = mon([q for s, v in res.items() if s != top for q in v]).reindex(idx).fillna(0.0)
    npos = sum(1 for v in res.values() if v and np.mean([q[2] for q in v]) > 0)
    fx = [q[2] for s in FX for q in res[s]]; sh = [q[2] for q in allt if q[1] < 0]; lo = [q[2] for q in allt if q[1] > 0]
    ga, gb_, gc, gd, ge = M.mean() > 0 and tt(M) >= 2.5, npos >= 10, tt(M2) >= 2.0, np.mean(fx) > 0, np.mean(sh) > 0
    L = ["# #11118：#1113 低波幅 20 日突破跨市場樣本外（Dukascopy H1 2005 → 2022-08）", "",
         f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；規則原封不動；成本 0.04×D1 ATR 中位、最低風險 0.01×中位（同 #1251）；{idx[0]}–{idx[-1]}；只讀研究，只測一次", "",
         "| 品種 | 張 | 每張平均 R | ΣR | 做多／做空每張 |", "|---|---|---|---|---|"]
    for s, v in res.items():
        x = np.array([q[2] for q in v]); sg = np.array([q[1] for q in v])
        L.append(f"| {s} | {len(x)} | {x.mean():+.3f} | {x.sum():+.1f} | {x[sg > 0].mean() if (sg > 0).any() else float('nan'):+.3f}／{x[sg < 0].mean() if (sg < 0).any() else float('nan'):+.3f} |")
    L += ["", "## 判決（預先登記）", "",
          f"- (a) 合計每月 R 平均 {M.mean():+.3f}、t {tt(M):+.2f}（≥ 2.5）→ {'✓' if ga else '✗'}",
          f"- (b) 每張平均為正品種 {npos}／16（≥ 10）→ {'✓' if gb_ else '✗'}",
          f"- (c) 剔走 ΣR 最高（{top}）後每月 t {tt(M2):+.2f}（≥ 2.0）→ {'✓' if gc else '✗'}",
          f"- (d) 外匯 7 隻合計每張 {np.mean(fx):+.3f}R → {'✓' if gd else '✗'}",
          f"- (e) 做空每張 {np.mean(sh):+.3f}R（做多 {np.mean(lo):+.3f}R）→ {'✓' if ge else '✗'}",
          f"- 合計 {len(allt)} 張", "",
          f"## 總結：{'✅ 機制跨市場成立' if all((ga, gb_, gc, gd, ge)) else '❌ 機制跨市場未成立 → 白皮書寫「黃金特有」'}", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
