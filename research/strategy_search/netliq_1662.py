"""[IDEAS #1662] 假設 H75：聯儲局「淨流動性」每週變動 → 之後一週美股。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/netliq_1662.py → NETLIQ_1662.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_1598 as B  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "NETLIQ_1662.md")
COST = 0.0002


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    wa, tg, rr = B.fred("WALCL"), B.fred("WDTGAL"), B.fred("RRPONTSYD"); rr = rr.reindex(pd.date_range("2003-01-01", "2026-10-31")).ffill(limit=4).fillna(0.0)
    nl = (wa - tg - rr.reindex(wa.index) * 1000.0).dropna()   # WALCL、WDTGAL 百萬美元；RRP 十億美元
    d = nl.diff().dropna(); d = d[d.index >= "2009-01-01"]
    out = ["# #1662：假設 H75 聯儲局「淨流動性」每週變動 → 之後一週美股", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED WALCL − WDTGAL − RRPONTSYD（星期三水平）；持倉＝公佈後星期五收市 → 下一個星期五收市；{len(d)} 週；只讀研究", "",
           "| 指數 | 期間 | 週數 | 順訊號回報（t） | 超額（扣全期平均，t） | NL 升嗰啲週 | NL 跌嗰啲週 | 升 − 跌（Welch t） | 扣成本（t） |", "|---|---|---|---|---|---|---|---|---|"]
    V = {}
    for n, tk in (("標普 500", "^GSPC"), ("納指 100", "^NDX")):
        s = PM.series(tk); rows = []
        for w, v in d.items():
            a = s.index.searchsorted(w + pd.Timedelta(days=2), side="right") - 1; b = s.index.searchsorted(w + pd.Timedelta(days=9), side="right") - 1   # 星期三＋2＝星期五
            if a >= 0 and b > a and b < len(s) and (w + pd.Timedelta(days=2) - s.index[a]).days <= 2:
                rows.append((w, v, s.iloc[b] / s.iloc[a] - 1))
        J = pd.DataFrame(rows, columns=["w", "d", "r"]).set_index("w"); J = J[J.d != 0]; J["s"] = np.sign(J.d); J["x"] = J.s * J.r; mu = J.r.mean(); J["e"] = J.s * (J.r - mu); V[n] = J
        for lab, lo, hi in (("2009–2026", "2009", "2027"), ("2009–2019", "2009", "2020"), ("2020–2026", "2020", "2027"), ("最近 3 年", "2023-11", "2027")):
            q = J[(J.index >= lo) & (J.index < hi)]; up, dn = q.r[q.s > 0], q.r[q.s < 0]
            out.append(f"| {n} | {lab} | {len(q)} | {pc(q.x.mean())}（{ts(q.x):+.2f}） | {pc(q.e.mean())}（{ts(q.e):+.2f}） | {pc(up.mean())}（{len(up)}） | {pc(dn.mean())}（{len(dn)}） | {pc(up.mean() - dn.mean())}（{welch(up, dn):+.2f}） | {pc(q.x.mean() - COST)}（{ts(q.x - COST):+.2f}） |")
    J = V["標普 500"]; a, b, l3 = J[J.index < "2020"], J[J.index >= "2020"], J[J.index >= "2023-11"]; sup = J.x.mean() > 0 and ts(J.x) >= 3 and a.x.mean() > 0 and b.x.mean() > 0; strg = b.x.mean() >= a.x.mean()
    exc = ts(J.e) >= 2.5 and welch(J.r[J.s > 0], J.r[J.s < 0]) >= 2.5; mon = sup and exc and (J.x - COST).mean() > 0 and ts(J.x - COST) >= 2 and (l3.x - COST).mean() > 0
    q3 = pd.qcut(J.d, 3, labels=["跌得多", "中間", "升得多"]); out += ["", "- 劑量（標普，按 NL 變動分三份，之後一週回報）：" + "、".join(f"{k} {pc(v.mean())}（t {ts(v):+.2f}）" for k, v in J.r.groupby(q3, observed=True)),
            f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；超額 {'✓' if exc else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('❌ 證偽' if J.e.mean() <= 0 else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
