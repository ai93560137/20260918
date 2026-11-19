"""[IDEAS #1618] 股票月尾再平衡喺 1970–1989（固定比重／目標日期基金普及之前）有冇。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/eqplacebo_1618.py → EQPLACEBO_1618.md"""
import datetime as dt
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import direction_1445 as DR  # noqa: E402
import paper_1482 as P       # noqa: E402

OUT = os.path.join(HERE, "EQPLACEBO_1618.md")


def main():
    joined, syn, zn = P.bonds(); out = ["# #1618：股票月尾再平衡喺 1970–1989 有冇（安慰劑）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；標普 ^GSPC；美債＝^TNX 孳息近似（存續期 7.5）；規則同 #1482；只讀研究", "",
                                        "| 期間 | 跑輸月數／跑贏月數 | 跑輸月份最後 5 日 | 跑贏月份最後 5 日 | 差（Welch t） |", "|---|---|---|---|---|"]
    R = {}
    for lab, a, b, bond in (("1970–1989（未用過）", "1970-02", "1989-12", syn), ("其中 1970–1979", "1970-02", "1979-12", syn), ("其中 1980–1989", "1980-01", "1989-12", syn), ("1990–2010-06（#1482，孳息近似／ZN 接駁）", "1990-01", "2010-06", joined), ("2010-07–2026-10（接駁，對照）", "2010-07", "2026-10", joined)):
        z, _ = P.leg("^GSPC", bond, False, a, b); lo, hi = z.r[z.rel < 0], z.r[z.rel >= 0]; d = float(lo.mean() - hi.mean()); t = DR.welch(np.array(lo), np.array(hi)); R[lab] = (d, t)
        out.append(f"| {lab} | {len(lo)}／{len(hi)} | {100 * lo.mean():+.3f}% | {100 * hi.mean():+.3f}% | {100 * d:+.3f}%（t {t:+.2f}） |")
    d, t = R["1970–1989（未用過）"]; d2 = R["2010-07–2026-10（接駁，對照）"][0]
    v = "安慰劑成立（以前冇）" if (d <= d2 / 2 and t < 2) else ("以前都有" if (d > 0 and t >= 2) else "未能判斷")
    out += ["", f"- 判決：**{v}**（門檻：1970–1989 差 ≤ {100 * d2 / 2:+.3f}% 而且 t < 2）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
