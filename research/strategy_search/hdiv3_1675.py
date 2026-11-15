"""[IDEAS #1675] 假設 H88：高息港股除淨前跑贏——按單次派息息率分組。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hdiv3_1675.py → HDIV3_1675.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H    # noqa: E402
import hdiv2_1652 as H2  # noqa: E402

OUT = os.path.join(HERE, "HDIV3_1675.md")
COST = 0.0050
ts, welch = H.ts, H.welch
BINS = (("1–2.5%", 0.01, 0.025), ("2.5–4%", 0.025, 0.04), ("≥ 4%", 0.04, 9.0))


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    hc, _ = H.fetch("^HSI"); E = H.events(H.TREAT + H.CTRL + H2.NEW, hc.pct_change())
    out = ["# #1675：假設 H88 高息港股除淨前跑贏——按單次派息息率分組", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；55 隻、{len(E)} 個事件；前窗＝除淨前 10 日超額（個股 − 恒指），按除淨日聚類；只讀研究", "",
           "| 息率組 | 事件數 | 2008–2026（t） | 2008–2016（t） | 2017–2026（t） | 2022–2026（t） | 2017–2026 扣 0.50%（t） |", "|---|---|---|---|---|---|---|"]
    G = {}
    for lab, lo, hi in BINS:
        e = E[(E.yld >= lo) & (E.yld < hi)]; P = e.groupby("d").pre.mean().sort_index(); G[lab] = P; a, b, c3 = P[P.index < "2017"], P[P.index >= "2017"], P[P.index >= "2022"]
        out.append(f"| {lab} | {len(e)} | {pc(P.mean())}（{ts(P):+.2f}） | {pc(a.mean())}（{ts(a):+.2f}） | {pc(b.mean())}（{ts(b):+.2f}） | {pc(c3.mean())}（{ts(c3):+.2f}） | {pc(b.mean() - COST)}（{ts(b - COST):+.2f}） |")
    lo_, mid, hi_ = (G[b[0]] for b in BINS); a, b, c3 = hi_[hi_.index < "2017"], hi_[hi_.index >= "2017"], hi_[hi_.index >= "2022"]
    dose = lo_.mean() < mid.mean() < hi_.mean() and welch(hi_, lo_) >= 2; keep = b.mean() >= 0.75 * a.mean() and ts(b) >= 2.5 and c3.mean() > 0; mon = (b - COST).mean() > 0 and ts(b - COST) >= 2
    out += ["", f"- 劑量 {'✓' if dose else '✗'}（≥ 4% − 1–2.5% Welch t {welch(hi_, lo_):+.2f}）；高息組冇減弱 {'✓' if keep else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 高息組有發現（只出影子提案）' if (dose and keep and mon) else '❌ 冇新發現（照舊：有效應但減弱）'}**",
            "- ≥ 4% 組逐年：" + "、".join(f"{y} {100 * x.mean():+.1f}%〔{len(x)}〕" for y, x in hi_.groupby(hi_.index.year)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
