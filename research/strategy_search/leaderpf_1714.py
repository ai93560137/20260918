"""[IDEAS #1714] 假設 H127：「帶頭市場放假」組合——內地休市做多港股＋美國休市做多歐洲股指。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/leaderpf_1714.py → LEADERPF_1714.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "LEADERPF_1714.md")
LO, HI = "2000-01-01", "2026-10-31"


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def rets(tk):
    s = PM.series(tk); r = s.pct_change().dropna(); return r[(r.index >= LO) & (r.index <= HI) & (r.index.dayofweek < 5) & (r.abs() < 0.15)]


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh, us = PM.series("000001.SS"), PM.series("^GSPC"); h = rets("^HSI"); c = pd.Series(~h.index.isin(sh.index), index=h.index); first = c & ~c.shift(1, fill_value=False); hk = h[c] - 0.0005 * first[c]
    E = pd.DataFrame({k: rets(k) for k in ("^GDAXI", "^FTSE", "^STOXX50E")}); eu = E.mean(axis=1)[E.count(axis=1) >= 2]; eu = eu[~eu.index.isin(us.index)] - 0.0003
    both = hk.index.intersection(eu.index); P = pd.concat([hk.drop(both), eu.drop(both), (hk[both] + eu[both]) / 2]).sort_index(); yrs = (pd.Timestamp(HI) - pd.Timestamp(LO)).days / 365.25
    out = ["# #1714：假設 H127「帶頭市場放假」組合——內地休市做多港股＋美國休市做多歐洲股指", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線 2000-01–2026-10；港股腳扣 0.05%／段、歐洲腳扣 0.03%／日；重疊 {len(both)} 日；只讀研究", "",
           "| 腳 | 期間 | 有倉日數 | 每日淨回報（t） | 為正 | 期內合計 |", "|---|---|---|---|---|---|"]
    def rows(lab, x):
        for pl, lo, hi in (("2000–2026", "2000", "2027"), ("2000–2008", "2000", "2009"), ("2009–2017", "2009", "2018"), ("2018–2026", "2018", "2027"), ("最近 3 年", "2023-11", "2027"), ("最近 12 個月", "2025-11", "2027")):
            q = x[(x.index >= lo) & (x.index < hi)]; out.append(f"| {lab} | {pl} | {len(q)} | {pc(q.mean())}（{ts(q):+.2f}） | {100 * (q > 0).mean():.0f}% | {100 * q.sum():+.1f}% |")
    rows("港股（內地休市）", hk); rows("歐洲（美國休市）", eu); rows("**組合**", P)
    th = [P[(P.index >= lo) & (P.index < hi)].mean() for lo, hi in (("2000", "2009"), ("2009", "2018"), ("2018", "2027"))]; l3 = lambda x: x[x.index >= "2023-11-01"].sum(); l1 = lambda x: x[x.index >= "2025-11-01"].sum()  # noqa: E731
    sup = ts(P) >= 3.5 and hk.mean() > 0 and eu.mean() > 0 and all(v > 0 for v in th); alive = l3(P) > 0 and l1(P) > 0 and l3(hk) > 0 and l3(eu) > 0
    ann = P.groupby(P.index.year).sum(); out += ["", f"- 冇槓桿年化 {100 * P.sum() / yrs:+.2f}%；按年 Sharpe {ann.mean() / ann.std():.2f}；每年約 {len(P) / yrs:.0f} 日有倉；蝕錢年數 {(ann < 0).sum()}／{len(ann)}"]
    for L in (1, 3, 5):
        e = (1 + L * P).cumprod(); out.append(f"- {L} 倍槓桿：複利年化 {100 * (e.iloc[-1] ** (1 / yrs) - 1):+.1f}%、最大回落 {100 * (e / e.cummax() - 1).min():.0f}%、最差一日 {100 * L * P.min():+.1f}%")
    out += [f"- 支持 {'✓' if sup else '✗'}（組合 t {ts(P):+.2f}）；仲有效 {'✓' if alive else '✗'}（最近 3 年：組合 {100 * l3(P):+.1f}%、港股 {100 * l3(hk):+.1f}%、歐洲 {100 * l3(eu):+.1f}%；最近 12 個月組合 {100 * l1(P):+.1f}%）",
            f"- 判決：**{'✅ 過關（樣本內；只出影子提案）' if (sup and alive) else ('❌ 統計上未過' if not sup else '❌ 近年唔夠好')}**", "- 按年合計（%）：" + "、".join(f"{y} {100 * v:+.1f}" for y, v in ann.items()), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
