"""[IDEAS #1569–#1570] 假設 H17：VIX ÷ 3 個月 VIX < 1 先持有股指，否則空倉；12 個股指，2008–2026。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/vixterm_1569.py → VIXTERM_1569.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import direction_1445 as DR     # noqa: E402
import goldlead_oos_1543 as GO  # noqa: E402
import premia_1453 as PM        # noqa: E402

OUT = os.path.join(HERE, "VIXTERM_1569.md")
COST = 0.0002


def sh(x):
    return float(x.mean() / x.std() * np.sqrt(252)) if x.std() > 0 else float("nan")


def mdd(x):
    c = (1 + x).cumprod(); return float((c / c.cummax() - 1).min())


def main():
    S = (GO.fred("VIXCLS") / GO.fred("VXVCLS")).dropna(); cal = pd.date_range("2008-01-01", "2026-10-31", freq="D"); raw = (S < 1).astype(float); US = ("標普 500", "納指 100")
    idx = [(n, t) for c, n, t, _ in DR.MK if c == "股指"]; ST, BH = {}, {}
    for n, tk in idx:
        s = PM.series(tk); r = s.pct_change().dropna(); r = r[(r.index >= "2008-01-02") & (r.index <= "2026-10-31")]
        # [改正 11-15] 回報 r[d]＝上一個當地交易日 p 收市 → d 收市；要喺 p 收市落盤，只可以用當時已知嘅美國收市：美國指數＝p 當日（同一刻），其他市場＝p 前一個曆日（當地收市早過美國收市）
        prev = pd.Series(r.index, index=r.index).shift(1); lag = 0 if n in US else 1; known = (prev - pd.Timedelta(days=lag)).dropna(); pos = pd.Series(raw.reindex(cal, method="ffill").reindex(known.values).values, index=known.index).reindex(r.index)
        ST[n] = pos * r - pos.diff().abs().fillna(0) * COST; BH[n] = r.where(pos.notna())
    ST, BH = pd.DataFrame(ST), pd.DataFrame(BH); pc = lambda x: f"{1e4 * x:+.2f} 點子"  # noqa: E731
    def al(a, b):
        d = pd.concat([a, b], axis=1).dropna(); return GO.ols(d.iloc[:, 0], d.iloc[:, 1], 5)
    P, B = ST.mean(axis=1).dropna(), BH.mean(axis=1).dropna(); h = len(P) // 2; a, t, be = al(P, B); a1, t1, _ = al(P.iloc[:h], B.iloc[:h]); a2, t2, _ = al(P.iloc[h:], B.iloc[h:]); r5 = P.index >= "2021-11-01"; a5, t5, _ = al(P[r5], B[r5])
    ok = a > 0 and t >= 2 and a1 > 0 and a2 > 0 and a5 > 0 and sh(P) >= sh(B) + 0.1; v = "✅ 支持" if ok else ("❌ 證偽" if a <= 0 else "未能判斷")
    out = ["# #1569–#1570：假設 H17 波幅期限結構擇時（12 個股指，2008–2026）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；VIX÷VIX3M < 1 先持有（佔 {100 * (S[S.index >= '2008-01-01'] < 1).mean():.0f}% 嘅日子）；轉倉成本 0.02%；1 點子＝0.01%；只讀研究", "",
           "## #1569 主測試（12 個指數等權）", "", "| | 每日平均 | Sharpe | 前半／後半 | 最近 5 年 | 最大回撤 |", "|---|---|---|---|---|---|",
           f"| 擇時 | {pc(P.mean())} | {sh(P):.2f} | {sh(P.iloc[:h]):.2f}／{sh(P.iloc[h:]):.2f} | {sh(P[r5]):.2f} | {100 * mdd(P):.0f}% |", f"| 一直持有 | {pc(B.mean())} | {sh(B):.2f} | {sh(B.iloc[:h]):.2f}／{sh(B.iloc[h:]):.2f} | {sh(B[B.index >= '2021-11-01']):.2f} | {100 * mdd(B):.0f}% |", "",
           f"- 張成 alpha {pc(a)}／日（t {t:+.2f}），beta {be:.2f}；前半 {pc(a1)}（t {t1:+.2f}）、後半 {pc(a2)}（t {t2:+.2f}）；最近 5 年 {pc(a5)}（t {t5:+.2f}）", f"- 判決：**{v}**", "", "## #1570 一般有效性同賺唔賺錢", "", "| 指數 | alpha／日（t） | 擇時 Sharpe | 一直持有 Sharpe | 擇時回撤 | 持有回撤 |", "|---|---|---|---|---|---|"]
    npos = 0
    for n in ST.columns:
        x, y = ST[n].dropna(), BH[n].dropna(); aa, tt, _ = al(x, y); npos += aa > 0; out.append(f"| {n} | {pc(aa)}（t {tt:+.2f}） | {sh(x):.2f} | {sh(y):.2f} | {100 * mdd(x):.0f}% | {100 * mdd(y):.0f}% |")
    nus = [n for n in ST.columns if n not in ("標普 500", "納指 100")]; Pn, Bn = ST[nus].mean(axis=1).dropna(), BH[nus].mean(axis=1).dropna(); an, tn, _ = al(Pn, Bn); okg = npos >= 9 and an > 0 and tn >= 2 and abs(mdd(P)) < 0.7 * abs(mdd(B))
    okm = sh(P) >= 0.5 and sh(P.iloc[:h]) > 0.3 and sh(P.iloc[h:]) > 0.3 and sh(P[r5]) > 0.5 and sh(P) >= sh(B) + 0.1
    out += ["", f"- (a) alpha 為正 {npos}／{ST.shape[1]} → {'✓' if npos >= 9 else '✗'}；(b) 非美國 {len(nus)} 個等權 alpha {pc(an)}（t {tn:+.2f}） → {'✓' if (an > 0 and tn >= 2) else '✗'}；(c) 回撤 {100 * mdd(P):.0f}% 對 {100 * mdd(B):.0f}% → {'✓' if abs(mdd(P)) < 0.7 * abs(mdd(B)) else '✗'} → **{'✅ 過' if okg else '❌ 未過'}**", f"- 賺錢：**{'✅ 合格' if okm else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
