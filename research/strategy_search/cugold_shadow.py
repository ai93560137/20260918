"""[IDEAS #1744] 觀察級紙上影子（唔落單）：銅金比 3 個月變動 → 下月美債 10 年期貨方向（#11038 規則原封不動）。
數據：Yahoo HG=F、GC=F（回測用 Stooq 黃金現貨；3 個月變動差別細）、ZN=F 日線月尾值；只計完整月。
前向＝2026-11-30 月尾訊號之後（2026-12 起）；判：滿 12 個月累計淨 > 0、月平均 > 0 → 前向冇反證（仍係觀察級）。
⏸ 11-18 暫停：使用者未選 #11038，唔排程；要重開先問使用者。
用法：python3 research/strategy_search/cugold_shadow.py → CUGOLD_SHADOW.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import calflow_shadow as CF   # noqa: E402  Yahoo 日線
import fx_shadow as FS        # noqa: E402  complete_cut

OUT = os.path.join(HERE, "CUGOLD_SHADOW.md")
FWD = pd.Timestamp("2026-12-31")
N_JUDGE, TC, LOOK = 12, 0.0002, 3


def monthly():
    d = pd.concat([CF.daily("HG=F").rename("cu"), CF.daily("GC=F").rename("au"), CF.daily("ZN=F").rename("zn")], axis=1).ffill(limit=5).dropna()
    cut = FS.complete_cut(d.index.max()); m = d[d.index <= cut].resample("ME").last()
    m["S"] = np.log(m.cu / m.au) - np.log(m.cu / m.au).shift(LOOK); m["pos"] = -np.sign(m.S).shift(1)
    m["x"] = m.pos * m.zn.pct_change(fill_method=None) - TC * m.pos.diff().abs().fillna(1)
    return m, cut


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    m, cut = monthly(); f = m.x[m.index >= FWD].dropna(); n = len(f)
    if n < N_JUDGE:
        v = f"未到（{n}／{N_JUDGE}）"
    else:
        g = f.iloc[:N_JUDGE]; v = "前向冇反證（仍係觀察級）" if g.sum() > 0 and g.mean() > 0 else "停記"
    last = m.dropna(subset=["S"]).iloc[-1]
    out = ["# 觀察級影子：銅金比 → 美債 10 年期貨（IDEAS #1744）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo HG=F／GC=F／ZN=F 月尾值，完整月到 {cut:%Y-%m}；轉倉扣 {100 * TC:.2f}%",
           f"- 前向由 {FWD:%Y-%m} 起；判：滿 {N_JUDGE} 個月累計淨 > 0、月平均 > 0 → 前向冇反證；否則停記。**唔落單；MT5 冇美債 CFD，實際渠道只有富途 CME；觀察級，唔可以直接上真倉**", "",
           f"- 最新訊號（{last.name:%Y-%m} 尾）：銅金比 3 個月變動 {100 * last.S:+.2f}% → 下個月 {'沽' if last.S > 0 else '買'} ZN", "",
           f"## 前向：{n} 個月；" + (f"累計 {pc(f.sum())}、月平均 {pc(f.mean())}" if n else "未有") + f"；判：{v}", ""]
    if n:
        out += ["| 月 | 持倉 | 淨回報 |", "|---|---|---|"] + [f"| {d:%Y-%m} | {'沽' if m.pos[d] < 0 else '買'} ZN | {pc(r)} |" for d, r in f.items()]
    md = "\n".join(out) + "\n"; print(md); open(OUT, "w", encoding="utf-8").write(md)


if __name__ == "__main__":
    main()
