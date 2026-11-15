"""[IDEAS #1682] 假設 H95：內地長假後重開第一日——A 股高開低走？規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/reopen_1682.py → REOPEN_1682.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX    # noqa: E402
import fund_1638 as F       # noqa: E402
import hkreopen_1658 as HR  # noqa: E402

OUT = os.path.join(HERE, "REOPEN_1682.md")
COST = 0.0006
ts = F.ts


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    R = F.runs().dropna()
    out = ["# #1682：假設 H95 內地長假後重開第一日——A 股高開低走？", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線開市／收市；休市段同 `fund_1638.runs()`（{len(R)} 段）；缺口 Gp＝重開日開市 ÷ 休市前收市 − 1；日內 I＝收市 ÷ 開市 − 1；只讀研究", "",
           "| 工具 | 期間 | 段數 | 缺口 Gp（t） | 日內 I（t） | I 為負 | 平常日 I | 沽空扣成本（t） | I 對恒指休市期回報斜率（t） |", "|---|---|---|---|---|---|---|---|---|"]
    V = {}
    for tk in ("510050.SS", "510300.SS"):
        E = HR.yahoo_ohlcv(tk); E = E[(E.v > 0) & (E.index <= "2026-11-10")]; E["g"] = E.o / E.c.shift(1) - 1; E["i"] = E.c / E.o - 1; E = E.dropna(); rows = []
        for end, row in R.iterrows():
            k = E.index.searchsorted(end, side="right")
            if 0 < k < len(E) and (E.index[k] - end).days <= 6:
                rows.append((end, E.g.iloc[k], E.i.iloc[k], row.ret))
        J = pd.DataFrame(rows, columns=["end", "g", "i", "hk"]).set_index("end"); J = J[J.g.abs() < 0.12]; V[tk] = J; base = E.i[E.i.abs() < 0.12].mean()
        for lab, lo, hi in (("全期", "2000", "2027"), ("2005–2015", "2005", "2016"), ("2016–2026", "2016", "2027"), ("最近 10 年", "2016-11", "2027")):
            q = J[(J.index >= lo) & (J.index < hi)]
            if len(q) < 12:
                continue
            b, t, _ = HR.ols(q.hk, q.i)
            out.append(f"| {tk} | {lab} | {len(q)} | {pc(q.g.mean())}（{ts(q.g):+.2f}） | {pc(q.i.mean())}（{ts(q.i):+.2f}） | {100 * (q.i < 0).mean():.0f}% | {pc(base)} | {pc(-q.i.mean() - COST)}（{ts(-q.i - COST):+.2f}） | {b:+.3f}（{t:+.2f}） |")
    try:
        s, _ = FX.load("CHIIDXUSD"); bj = s.index.tz_convert("Asia/Shanghai"); df = pd.DataFrame({"r": s.values, "h": bj.hour, "d": bj.normalize().tz_localize(None)}); day = df[df.h.isin([9, 10, 11, 13, 14])].groupby("d").r.sum(); x = []
        for end in R.index:
            k = day.index.searchsorted(end, side="right")
            if k < len(day) and (day.index[k] - end).days <= 6:
                x.append(day.iloc[k])
        x = pd.Series(x); cfd = f"A50 CFD 重開日北京 9–15 點合計 {pc(x.mean())}（t {ts(x):+.2f}，{len(x)} 段）；平常日 {pc(day.mean())}"; cfd_ok = x.mean() < 0
    except Exception as exc:  # noqa: BLE001
        cfd, cfd_ok = f"A50 CFD 冇數據 {str(exc)[:40]}", False
    J = V["510050.SS"]; a, b, l10 = J[J.index < "2016"].i, J[J.index >= "2016"].i, J[J.index >= "2016-11"].i; sl = HR.ols(J.hk, J.i)
    sup = J.i.mean() < 0 and ts(J.i) <= -2.5 and a.mean() < 0 and b.mean() < 0 and V["510300.SS"].i.mean() < 0 and cfd_ok; rel = sl[0] < 0 and sl[1] <= -2; mon = sup and (-J.i - COST).mean() > 0 and ts(-J.i - COST) >= 2 and (-l10 - COST).mean() > 0
    out += ["", f"- {cfd}", f"- 支持高開低走 {'✓' if sup else '✗'}；同休市期升幅有關 {'✓' if rel else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('✅ 統計上支持' if sup else ('❌ 證偽' if J.i.mean() >= 0 else '❌ 冇發現／未能判斷'))}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
