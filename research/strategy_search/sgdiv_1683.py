"""[IDEAS #1683] 假設 H96：新加坡高息股同房託除淨前 10 日跑贏海峽時報。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/sgdiv_1683.py → SGDIV_1683.md"""
import datetime as dt
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H    # noqa: E402
import jpdiv_1667 as JP  # noqa: E402

OUT = os.path.join(HERE, "SGDIV_1683.md")
SG = ["D05", "O39", "U11", "Z74", "C38U", "A17U", "N2IU", "M44U", "ME8U", "BUOU", "J69U", "T82U", "K71U", "AJBU", "S68", "U96", "BN4", "G13", "Y92", "F34", "S63", "V03", "C09", "U14"]
COST = 0.0030
ts = H.ts


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    bc, _ = H.fetch("^STI"); E = JP.events(SG, ".SI", bc.pct_change()); g = E.groupby("d"); P, Q, R = g.pre.mean().sort_index(), g.post.mean().sort_index(), g.raw.mean().sort_index()
    out = ["# #1683：假設 H96 新加坡高息股同房託除淨前 10 日跑贏海峽時報", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線同派息記錄；{len(E)} 次派息、{E.code.nunique()} 隻、{len(P)} 個除淨日（聚類）；只讀研究", "",
           "| 期間 | 除淨日數 | 前窗超額（t） | 為正 | 後窗超額（t） | 前窗原始回報（t） | 扣 0.30%（t） |", "|---|---|---|---|---|---|---|"]
    for lab, lo, hi in (("2008–2026", "2008", "2027"), ("2008–2016", "2008", "2017"), ("2017–2026", "2017", "2027"), ("2022–2026", "2022", "2027")):
        m = (P.index >= lo) & (P.index < hi); x = P[m]
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())}（{ts(x):+.2f}） | {100 * (x > 0).mean():.0f}% | {pc(Q[m].mean())}（{ts(Q[m]):+.2f}） | {pc(R[m].mean())}（{ts(R[m]):+.2f}） | {pc(x.mean() - COST)}（{ts(x - COST):+.2f}） |")
    a, b, c3 = P[P.index < "2017"], P[P.index >= "2017"], P[P.index >= "2022"]; sup = P.mean() > 0 and ts(P) >= 3 and a.mean() > 0 and b.mean() > 0; keep = b.mean() >= 0.75 * a.mean(); n = P - COST; mon = sup and n.mean() > 0 and ts(n) >= 2 and (c3 - COST).mean() > 0
    out += ["", f"- 支持 {'✓' if sup else '✗'}；冇減弱 {'✓' if keep else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and keep and mon) else ('✅ 統計上支持' if sup else ('❌ 證偽' if P.mean() <= 0 else '❌ 冇發現／未能判斷'))}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
