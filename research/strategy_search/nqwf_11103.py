"""[IDEAS #11103] NAS100 1 小時通道只做多，逐年 walk-forward 揀 K。規格同門檻以 IDEAS 預先登記為準（11-18 02:49 UTC），只測一次。
數據：GCS xau/sig/duka_h1_usatechidxusd（只讀；載入同校正用 nqeu_11100.h1）。
用法：python3 research/strategy_search/nqwf_11103.py → NQWF_11103.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nqeu_11100 as E   # noqa: E402

OUT = os.path.join(HERE, "NQWF_11103.md")
KS = (2, 4, 8, 16, 24, 48)


def sim(d, k):
    up = d.h.rolling(k).max().shift(1).values; dn = d.l.rolling(k).min().shift(1).values
    o, h, l, t = d.o.values, d.h.values, d.l.values, d.t.values; pos, tr, held = 0, [], np.zeros(len(d), bool)
    for i in range(len(d)):
        if up[i] != up[i]:
            continue
        if pos:
            held[i] = True
            if l[i] <= dn[i]:
                px = min(o[i], dn[i]); tr.append((t[i], px / e - 1 - E.SPREAD - E.SWAP * E.swap_nights(t0, t[i]))); pos = 0
            continue
        if h[i] >= up[i]:
            e = max(o[i], up[i]); t0 = t[i]; held[i] = True
            if l[i] <= dn[i]:
                tr.append((t[i], dn[i] / e - 1 - E.SPREAD)); continue
            pos = 1
    s = pd.Series([x[1] for x in tr], index=pd.to_datetime([x[0] for x in tr], unit="s"))
    ex = pd.Series(held.astype(float), index=pd.to_datetime(t, unit="s"))
    return s, ex


def sharpe(x):
    dly = x.groupby(x.index.date).sum()
    return float(dly.mean() / dly.std(ddof=1) * np.sqrt(252)) if len(dly) > 20 and dly.std() > 0 else -9.0


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    d = E.h1("usatechidxusd"); d = d[pd.to_datetime(d.t, unit="s") < "2026-11-01"].reset_index(drop=True)
    R = {k: sim(d, k) for k in KS}; px = pd.Series(d.c.values, index=pd.to_datetime(d.t, unit="s"))
    oos, picks, exp_m = [], [], []
    for y in range(2015, 2027):
        sc = {k: sharpe(R[k][0][(R[k][0].index.year >= y - 3) & (R[k][0].index.year < y)]) for k in KS}; kb = max(sc, key=sc.get); picks.append((y, kb, sc[kb]))
        s, ex = R[kb]; oos.append(s[s.index.year == y]); exp_m.append(ex[ex.index.year == y])
    S = pd.concat(oos); EX = pd.concat(exp_m)
    M = S.groupby(S.index.to_period("M")).sum(); mret = px.resample("ME").last().pct_change(); mret.index = mret.index.to_period("M")
    expo = EX.groupby(EX.index.to_period("M")).mean(); BH = (expo * mret.reindex(expo.index)).dropna(); M = M.reindex(BH.index).fillna(0.0)
    A, B = M[M.index.year <= 2020], M[M.index.year >= 2021]; l3, l12 = M[M.index >= pd.Period("2023-11", "M")], M[M.index >= pd.Period("2025-11", "M")]
    c1 = M.mean() > 0 and ts(M) >= 2.5; c2 = np.sign(A.mean()) == np.sign(B.mean()) and B.mean() >= 0.5 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0; beat = M.mean() > BH.mean()
    ok = c1 and c2 and c3
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    out = ["# #11103：NAS100 1 小時通道只做多——逐年 walk-forward", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 1 小時；K 菜單 {KS}；每年用之前 3 年扣成本 Sharpe 揀 K；成本 spread 0.0115%＋swap 0.03%／晚；只讀研究，只測一次", "",
           "- 每年揀嘅 K：" + "、".join(f"{y} K={k}（Sharpe {s:.2f}）" for y, k, s in picks), "",
           "| 組（樣本外每月） | 月數 | 每月 | t | 為正 | 年化 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**walk-forward 串連 2015–2026**", M), ("前半 2015–2020", A), ("後半 2021–2026", B), ("最近 3 年", l3), ("最近 12 個月", l12),
                   ("同曝險買入持有（對照）", BH), ("策略 − 同曝險買入持有", M - BH)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {pc(12 * x.mean())} |")
    out += ["", f"- 平均曝險 {100 * EX.mean():.0f}%；筆數 {len(S)}", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；跑贏同曝險買入持有：{'是' if beat else '否（即係食升市）'}",
            "- 按年：" + "、".join(f"{y} {pc(g.sum())}" for y, g in M.groupby(M.index.year)), "",
            f"## 判決：**{('✅ 合格' + ('' if beat else '（⚠ 但跑輸同曝險買入持有＝食升市）')) if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
