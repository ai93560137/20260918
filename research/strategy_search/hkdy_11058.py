"""[IDEAS #11058] 假設 R59：港股高息因子（恒指成分股股息率最高三分一跑贏最低三分一）。規格同門檻以 IDEAS 預先登記為準（11-17 12:43 UTC），只測一次。
用法：DIV_DIR=<富途派息快取> python3 research/strategy_search/hkdy_11058.py → HKDY_11058.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H        # noqa: E402
import hkpaydate_11007 as P  # noqa: E402

OUT = os.path.join(HERE, "HKDY_11058.md")
START, END, COST, SPLIT, HSI_DY = "2009-01-01", "2026-10-31", 0.0035, "2018-01-01", 0.035


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    codes = sorted(set(P.ann().code.str[-4:])); C, D, TR = {}, {}, {}
    for c4 in codes:
        try:
            c, dv = H.fetch(c4 + ".HK")
        except Exception as exc:  # noqa: BLE001
            print("冇數據", c4, str(exc)[:50]); continue
        c = c[c.index <= END]; d = dv.reindex(c.index).fillna(0) if len(dv) else pd.Series(0.0, index=c.index)
        r = ((c + d) / c.shift(1) - 1).where(lambda x: x.abs() < 0.5); C[c4] = c; D[c4] = d; TR[c4] = (1 + r.fillna(0)).cumprod()
    C, D, TR = pd.DataFrame(C), pd.DataFrame(D).fillna(0), pd.DataFrame(TR)
    hsi, _ = H.fetch("^HSI"); hsi = hsi[hsi.index <= END]
    me = C.index[C.index.to_series().groupby(C.index.to_period("M")).transform("max") == C.index]; me = me[me >= pd.Timestamp(START) - pd.offsets.MonthEnd(1)]
    D365 = D.rolling("365D").sum(); LS, TOP, LS5 = {}, {}, {}
    for i in range(len(me) - 1):
        t0, t1 = me[i], me[i + 1]; px = C.loc[t0]; ok = px.notna() & TR.loc[t1].notna()
        if ok.sum() < 30:
            continue
        dy = (D365.loc[t0] / px)[ok]; k = len(dy) // 3; hi, lo = dy.nlargest(k).index, dy.nsmallest(k).index
        r = TR.loc[t1] / TR.loc[t0] - 1; LS[t1] = r[hi].mean() - r[lo].mean()
        h = hsi.asof(t1) / hsi.asof(t0) - 1 + HSI_DY / 12; TOP[t1] = r[hi].mean() - h - COST
        k0 = C.index.get_loc(t0) + 5
        if k0 < C.index.get_loc(t1):
            r5 = TR.loc[t1] / TR.iloc[k0] - 1; LS5[t1] = r5[hi].mean() - r5[lo].mean()
    LS, TOP, LS5 = pd.Series(LS), pd.Series(TOP), pd.Series(LS5)
    ts = lambda x: float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 else float("nan")  # noqa: E731
    a, b = LS[LS.index < SPLIT], LS[LS.index >= SPLIT]; l3, l12 = TOP[TOP.index >= "2023-11-01"], TOP[TOP.index >= "2025-11-01"]
    c1 = LS.mean() > 0 and ts(LS) >= 2.5; c2 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean(); c3 = TOP.mean() > 0 and ts(TOP) >= 2.0 and l3.sum() > 0 and l12.sum() > 0; c4 = LS5.mean() > 0
    ok = c1 and c2 and c3 and c4
    out = ["# #11058：假設 R59 港股高息因子", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；恒指成分股（而家名單）{C.shape[1]} 隻；DY＝過去 365 日現金股息 ÷ 月尾價；買最高三分一、沽最低三分一；總回報；{LS.index[0]:%Y-%m}–{LS.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 組 | 月數 | 每月平均 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**多空（未扣成本）**", LS), ("前半（–2017）", a), ("後半（2018 起）", b), ("可交易：高息 − 恒指（扣 0.35%）", TOP), ("可交易 最近 3 年", l3), ("可交易 最近 12 個月", l12), ("遲 5 日 多空", LS5)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {pc(x.sum())} |")
    out += ["", f"- (1) 多空 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 可交易：{'✓' if c3 else '✗'}；(4) 遲 5 日：{'✓' if c4 else '✗'}",
            "- 按年多空：" + "、".join(f"{y} {pc(g.sum())}" for y, g in LS.groupby(LS.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
