"""[IDEAS #11028] 假設 R29：恒指期貨 15 分鐘急動——放量延續、縮量回吐？規格同門檻以 IDEAS 預先登記為準（11-17 06:25 UTC），只測一次。
用法：HSIMAIN_DIR=<期貨快取> python3 research/strategy_search/hkvol_11028.py → HKVOL_11028.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkbasis_11026 as HB   # noqa: E402  SLOTS
import hkclose_1727 as K     # noqa: E402
import hkround_11013 as HR   # noqa: E402  load_ohlc（含成交量）

OUT = os.path.join(HERE, "HKVOL_11028.md")
COST = 0.00015
SPLIT = "2022-11-01"


def dts(x):
    """按日聚合後嘅 t。"""
    d = x.groupby(level=0).sum()
    return float(d.mean() / d.std(ddof=1) * np.sqrt(len(d))) if len(d) > 5 and d.std() > 0 else float("nan")


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    D = HR.load_ohlc(); D["d"] = D.time_hkt.dt.normalize(); D["hm"] = D.time_hkt.dt.strftime("%H:%M")
    mins = lambda s: int(s[:2]) * 60 + int(s[3:])  # noqa: E731
    D["m"] = D.hm.map(mins)
    rows = []
    for day, g in D.groupby("d"):
        c = g.set_index("m").close; cv = g.set_index("m").volume.cumsum()
        for s in HB.SLOTS:
            t = mins(s)
            if all(k in c.index for k in (t - 15, t, t + 15)):
                rows.append((day, s, c[t] / c[t - 15] - 1, cv[t] - cv[t - 15], c[t + 15] / c[t] - 1))
    G = pd.DataFrame(rows, columns=["d", "slot", "x", "vol", "y"]).sort_values(["slot", "d"])
    G = G[(G.x.abs() < 0.05) & (G.y.abs() < 0.05)]
    G["v"] = G.vol / G.groupby("slot").vol.transform(lambda z: z.rolling(20, min_periods=20).median().shift(1))
    G["thr"] = G.groupby("slot").x.transform(lambda z: z.abs().rolling(250, min_periods=250).quantile(0.8).shift(1))
    S = G[G.thr.notna() & G.v.notna() & (G.x.abs() > G.thr)].copy(); S["c"] = np.sign(S.x) * S.y
    hi, lo = S[S.v >= 1.5].set_index("d").c, S[S.v <= 0.8].set_index("d").c
    def welch(a, b):
        a, b = a.groupby(level=0).mean(), b.groupby(level=0).mean()
        return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))
    tw = welch(hi, lo); twA = welch(hi[hi.index < SPLIT], lo[lo.index < SPLIT]); twB = welch(hi[hi.index >= SPLIT], lo[lo.index >= SPLIT])
    dA = hi[hi.index < SPLIT].mean() - lo[lo.index < SPLIT].mean(); dB = hi[hi.index >= SPLIT].mean() - lo[lo.index >= SPLIT].mean()
    c1 = (hi.mean() - lo.mean()) > 0 and tw >= 3.0 and dA > 0 and dB > 0
    out = ["# #11028：假設 R29 恒指期貨 15 分鐘急動——放量延續、縮量回吐？", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HK.HSImain 1 分鐘 K（含成交量）日市；{K.START[:7]}–{K.END[:7]}；急動格＝|x| 大過之前 250 日同時段第 80 百分位；v＝成交量 ÷ 同時段之前 20 日中位數；單位：點子；只讀研究，只測一次", "",
           "## 統計關：急動之後 15 分鐘順方向回報 sign(x)·y", "", "| 組 | 格數 | 平均 | 為正 |", "|---|---|---|---|",
           f"| 放量（v ≥ 1.5） | {len(hi)} | {bp(hi.mean())} | {100 * (hi > 0).mean():.0f}% |", f"| 中間 | {int(((S.v > 0.8) & (S.v < 1.5)).sum())} | {bp(S.c[(S.v > 0.8) & (S.v < 1.5)].mean())} | |",
           f"| 縮量（v ≤ 0.8） | {len(lo)} | {bp(lo.mean())} | {100 * (lo > 0).mean():.0f}% |",
           f"| 放量 − 縮量 | | {bp(hi.mean() - lo.mean())} | Welch t {tw:+.2f}（前半 {bp(dA)}，t {twA:+.2f}；後半 {bp(dB)}，t {twB:+.2f}） |", "",
           f"- 統計關（差 > 0、t ≥ 3、前後半同號）：{'✓' if c1 else '✗'}", "",
           "## 交易關（持 15 分鐘，扣 1.5 點子）", "", "| 做法 | 筆數 | 每筆淨 | 每日 t | 前半 | 後半 | 最近 3 年合計 | 最近 12 個月合計 | 過關 |", "|---|---|---|---|---|---|---|---|---|"]
    res = []
    for lab, x in (("(甲) 放量急動順勢", hi - COST), ("(乙) 縮量急動反向", -lo - COST)):
        a, b = x[x.index < SPLIT], x[x.index >= SPLIT]; l3, l12 = x[x.index >= "2023-11-01"], x[x.index >= "2025-11-01"]
        ok = x.mean() > 0 and dts(x) >= 2.5 and a.mean() > 0 and b.mean() > 0 and l3.sum() > 0 and l12.sum() > 0; res.append(ok)
        out.append(f"| {lab} | {len(x)} | {bp(x.mean())} | {dts(x):+.2f} | {bp(a.mean())} | {bp(b.mean())} | {bp(l3.sum())} | {bp(l12.sum())} | {'✓' if ok else '✗'} |")
    out += ["", f"## 判決：**{'✅ 合格' if (c1 and any(res)) else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
