"""[IDEAS #1679] 假設 H92：內地長假期嘅「休市風險溢價」。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/closureprem_1679.py → CLOSUREPREM_1679.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fund_1638 as F     # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "CLOSUREPREM_1679.md")
COST = 0.0010
ts = F.ts


def span(tk, R):
    s = PM.series(tk); s = s[(s.index >= "1999-12-01") & (s.index <= "2026-11-10")]; mu = s.pct_change().mean(); out = {}
    for end, row in R.iterrows():
        k = s.index.searchsorted(end, side="right")           # 重開第一日
        if 0 < k < len(s):
            out[end] = (s.iloc[k] / s.iloc[k - 1] - 1, (s.index[k] - s.index[k - 1]).days)
    d = pd.DataFrame(out, index=["S", "gap"]).T; return d, mu


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    R = F.runs().dropna(); R["H"] = (1 + R.ret) * (1 + R.reopen) - 1
    out = ["# #1679：假設 H92 內地長假期嘅「休市風險溢價」", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；{len(R)} 個休市段（香港有開市嘅內地休市期）；S＝A 股由休市前最後收市到重開第一日收市；H＝恒指同一段（休市期累計＋重開第一日）；只讀研究", "",
           "| 指數 | 期間 | 段數 | 跨假期回報 S（t） | 為正 | 超額（扣平常日均，t） | 扣 0.10%（t） | 恒指同段 H（t） | H − S（t） | S 同 H 相關 |", "|---|---|---|---|---|---|---|---|---|---|"]
    V = {}
    for n, tk in (("上證", "000001.SS"), ("深證成指", "399001.SZ")):
        d, mu = span(tk, R); J = R.join(d, how="inner"); J = J[J.S.abs() < 0.25]; J["ex"] = J.S - mu; V[n] = J
        for lab, lo, hi in (("2000–2026", "2000", "2027"), ("2000–2012", "2000", "2013"), ("2013–2026", "2013", "2027"), ("最近 10 年", "2016-11", "2027")):
            q = J[(J.index >= lo) & (J.index < hi)]
            out.append(f"| {n} | {lab} | {len(q)} | {pc(q.S.mean())}（{ts(q.S):+.2f}） | {100 * (q.S > 0).mean():.0f}% | {pc(q.ex.mean())}（{ts(q.ex):+.2f}） | {pc(q.S.mean() - COST)}（{ts(q.S - COST):+.2f}） | {pc(q.H.mean())}（{ts(q.H):+.2f}） | {pc((q.H - q.S).mean())}（{ts(q.H - q.S):+.2f}） | {np.corrcoef(q.S, q.H)[0, 1]:+.2f} |")
    J = V["上證"]; a, b, l10 = J[J.index < "2013"].S, J[J.index >= "2013"].S, J[J.index >= "2016-11"].S; Z = V["深證成指"]
    prem = J.S.mean() > 0 and ts(J.S) >= 3 and a.mean() > 0 and b.mean() > 0 and Z.S.mean() > 0; exc = ts(J.ex) >= 2.5; info = abs(ts(J.H - J.S)) < 2 and np.corrcoef(J.S, J.H)[0, 1] > 0.5; trade = (J.S - COST).mean() > 0 and ts(J.S - COST) >= 2.5 and (l10 - COST).mean() > 0
    out += ["", f"- 上證跨假期平均相隔 {J.gap.mean():.1f} 個日曆日；按長短：" + "、".join(f"{lab} {pc(J.S[m].mean())}（t {ts(J.S[m]):+.2f}，{int(m.sum())} 段）" for lab, m in (("相隔 ≤ 4 日", J.gap <= 4), ("5–7 日", (J.gap >= 5) & (J.gap <= 7)), ("≥ 8 日", J.gap >= 8))),
            f"- 有休市溢價 {'✓' if prem else '✗'}；超額 {'✓' if exc else '✗'}；消息而唔係壓力 {'✓' if info else '✗'}；可交易 {'✓' if trade else '✗'}", f"- 判決：**{'✅ 支持休市風險溢價' if (prem and exc) else ('❌ 證偽' if J.S.mean() <= 0 else '❌ 未夠證據')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
