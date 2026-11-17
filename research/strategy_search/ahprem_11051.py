"""[IDEAS #11051] 假設 R52：A／H 股溢價均值回歸。規格同門檻以 IDEAS 預先登記為準（11-17 12:32 UTC），只測一次。
用法：python3 research/strategy_search/ahprem_11051.py → AHPREM_11051.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H  # noqa: E402

OUT = os.path.join(HERE, "AHPREM_11051.md")
PAIRS = ("0939/601939、1398/601398、3988/601988、1288/601288、3328/601328、2628/601628、2318/601318、2601/601601、1339/601319、0857/601857、0386/600028、1088/601088、2899/601899、"
         "0914/600585、1171/600188、2333/601633、1211/002594、3968/600036、0998/601998、1988/600016、6030/600030、6837/600837、1186/601186、0390/601390、1800/601800、0753/601111、"
         "0670/600115、1055/600029、1919/601919、0358/600362、0347/000898、2600/601600、1766/601766、3993/603993、6818/601818、2202/000002、0168/600600、2238/601238").split("、")
START, END, COST, SPLIT = "2009-01-01", "2026-10-31", 0.0035, "2018-01-01"


def tr(tk):
    c, dv = H.fetch(tk); c = c[c.index <= END]; d = dv.reindex(c.index).fillna(0) if len(dv) else 0
    r = ((c + d) / c.shift(1) - 1).where(lambda x: x.abs() < 0.5); return (1 + r.fillna(0)).cumprod()


def fx():
    f = lambda s: pd.read_csv(os.path.join(HERE, "..", "macro_data", f"fred_{s}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna()  # noqa: E731
    a, b = f("DEXHKUS"), f("DEXCHUS"); a.index = pd.to_datetime(a.index); b.index = pd.to_datetime(b.index); return (a / b).rename("hkd_per_cny")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    k = fx(); Z, HT = {}, {}
    for p in PAIRS:
        h, a = p.split("/"); a_tk = a + (".SZ" if a.startswith("0") else ".SS")
        try:
            th, ta = tr(h + ".HK"), tr(a_tk)
        except Exception as exc:  # noqa: BLE001
            print("冇數據", p, str(exc)[:50]); continue
        d = pd.concat([th.rename("h"), ta.rename("a"), k], axis=1).ffill(limit=3).dropna(); d = d[d.index.isin(th.index)]
        P = np.log(d.a * d.hkd_per_cny / d.h); z = (P - P.rolling(250).mean().shift(1)) / P.rolling(250).std().shift(1)
        Z[h] = z; HT[h] = th
    Z, HT = pd.DataFrame(Z), pd.DataFrame(HT).ffill(limit=3)
    me = HT.groupby(HT.index.to_period("M")).tail(1).index; me = me[(me >= pd.Timestamp(START) - pd.offsets.MonthEnd(1)) & (me <= pd.Timestamp(END))]
    LS, TOP, LS5, n = {}, {}, {}, []
    for i in range(len(me) - 1):
        t0, t1 = me[i], me[i + 1]; z = Z.loc[:t0].iloc[-1].dropna() if len(Z.loc[:t0]) else pd.Series(dtype=float)
        r = (HT.loc[t1] / HT.loc[t0] - 1).reindex(z.index).dropna(); z = z.reindex(r.index)
        if len(z) < 12:
            continue
        q = len(z) // 3; hi, lo = z.nlargest(q).index, z.nsmallest(q).index
        LS[t1] = r[hi].mean() - r[lo].mean(); TOP[t1] = r[hi].mean() - r.mean() - COST; n.append(len(z))
        k0 = HT.index.get_loc(t0) + 5
        if k0 < HT.index.get_loc(t1):
            r5 = (HT.loc[t1] / HT.iloc[k0] - 1).reindex(z.index).dropna(); LS5[t1] = r5.reindex(hi).mean() - r5.reindex(lo).mean()
    LS, TOP, LS5 = pd.Series(LS), pd.Series(TOP), pd.Series(LS5)
    ts = lambda x: float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 else float("nan")  # noqa: E731
    a, b = LS[LS.index < SPLIT], LS[LS.index >= SPLIT]; l3, l12 = TOP[TOP.index >= "2023-11-01"], TOP[TOP.index >= "2025-11-01"]
    pre, post = LS[LS.index < "2014-11-30"], LS[LS.index >= "2014-11-30"]
    c1 = LS.mean() > 0 and ts(LS) >= 2.5; c2 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean(); c3 = TOP.mean() > 0 and ts(TOP) >= 2.5 and l3.sum() > 0 and l12.sum() > 0; c4 = LS5.mean() > 0
    ok = c1 and c2 and c3 and c4
    out = ["# #11051：假設 R52 A／H 股溢價均值回歸", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；{Z.shape[1]} 對 A＋H（含息總回報）；z＝溢價對之前 250 日；每月買 z 最高三分一 H 股、沽最低三分一；每月平均 {np.mean(n):.0f} 對；{LS.index[0]:%Y-%m}–{LS.index[-1]:%Y-%m}；只讀研究，只測一次", "",
           "| 組 | 月數 | 每月平均 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**多空（未扣成本）**", LS), ("前半（–2017）", a), ("後半（2018 起）", b), ("可交易：最高三分一 − 全部，扣 0.35%", TOP), ("可交易 最近 3 年", l3), ("可交易 最近 12 個月", l12), ("遲 5 日入場 多空", LS5), ("只報：互聯互通前（–2014-10）", pre), ("只報：互聯互通後", post)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {pc(x.sum())} |")
    out += ["", f"- (1) 多空 t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 可交易：{'✓' if c3 else '✗'}；(4) 遲 5 日：{'✓' if c4 else '✗'}",
            "- 按年多空：" + "、".join(f"{y} {pc(g.sum())}" for y, g in LS.groupby(LS.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
