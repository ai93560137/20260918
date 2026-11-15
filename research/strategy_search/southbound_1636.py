"""[IDEAS #1636] 假設 H50：港股通南向停開（內地休市、香港開市）嘅日子，港股表現。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/southbound_1636.py → SOUTHBOUND_1636.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "SOUTHBOUND_1636.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh = PM.series("000001.SS"); out = ["# #1636：假設 H50 港股通南向停開嘅日子，港股表現", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；停開日＝香港開市而上證冇開市嘅平日；只讀研究", ""]
    res = {}
    for nm, tk in (("恒生指數", "^HSI"), ("國企指數（描述）", "^HSCE")):
        h = PM.series(tk); h = h[(h.index >= "2000-01-01") & (h.index <= "2026-10-31")]; r = h.pct_change().dropna(); closed = pd.Series(~r.index.isin(sh.index), index=r.index); reopen = closed.shift(1).fillna(False) & ~closed
        out += [f"## {nm}", "", "| 期間 | 停開日數 | 停開日平均（t） | 其他日子平均 | 差距（Welch t） | 重開第一日（t，日數） |", "|---|---|---|---|---|---|"]
        for lab, a, b in (("2000–2014-11（港股通之前，對照）", "2000-01-01", "2014-11-16"), ("2015–2019", "2015-01-01", "2019-12-31"), ("2020–2026", "2020-01-01", "2026-10-31"), ("其中 2023–2026", "2023-01-01", "2026-10-31")):
            x = r[(r.index >= a) & (r.index <= b)]; c = closed[x.index]; ro = reopen[x.index]; d = x[c].mean() - x[~c].mean(); t = welch(x[c], x[~c]); res[(nm, lab)] = (d, t, x[c])
            out.append(f"| {lab} | {int(c.sum())} | {pc(x[c].mean())}（{ts(x[c]):+.2f}） | {pc(x[~c].mean())} | {pc(d)}（{t:+.2f}） | {pc(x[ro].mean())}（{ts(x[ro]):+.2f}，{int(ro.sum())}） |")
        out.append("")
    d, t, xc = res[("恒生指數", "2020–2026")]; d0, t0, _ = res[("恒生指數", "2000–2014-11（港股通之前，對照）")]; d1 = res[("恒生指數", "2015–2019")][0]; n = -xc - 0.0005
    sup = d < 0 and t <= -2; grow = d < d1; plc = abs(t0) < 1.5; mon = n.mean() > 0 and ts(n) >= 2
    out += [f"- 支持 {'✓' if sup else '✗'}（2020–2026 差距 {pc(d)}，t {t:+.2f}）；加強緊 {'✓' if grow else '✗'}（2015–2019 差距 {pc(d1)}）；對照乾淨 {'✓' if plc else '✗'}（港股通之前差距 {pc(d0)}，t {t0:+.2f}）；賺錢 {'✓' if mon else '✗'}（停開日做空扣 0.05%：{pc(n.mean())}，t {ts(n):+.2f}）",
            f"- 判決：**{'✅ 有發現' if (sup and plc and mon) else ('部分支持' if sup else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
