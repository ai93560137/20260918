"""[IDEAS #1615] 1980 年代有月底拍賣但未有債券指數基金：嗰陣有冇月尾效應。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/bondauc80_1615.py → BONDAUC80_1615.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import auction_1610 as AU  # noqa: E402
import bondmech_1604 as BM4  # noqa: E402

OUT = os.path.join(HERE, "BONDAUC80_1615.md")
ts, welch = BM4.ts, BM4.welch


def main():
    A = AU.auctions(); A = A[A.security_term.astype(str).str.match(r"^(2-Year|5-Year|7-Year|1-Year 1[01]-Month|4-Year 1[01]-Month|6-Year 1[01]-Month)")]; ad = pd.DatetimeIndex(sorted(set(A.auction_date)))
    y = BM4.fred("DGS10"); dy = y.diff().dropna(); w, z = BM4.windows("DGS10"); late = {}
    for m, x in dy.groupby(dy.index.to_period("M")):
        if len(x) >= 12:
            a = ad[(ad >= x.index[0]) & (ad <= x.index[-1])]; late[m] = bool(len(a) and a[-1] >= x.index[-6])
    late = pd.Series(late); zl = z[late.reindex(z.index).fillna(False).astype(bool)]; wl = w.reindex(zl.index)
    P = lambda a, c: zl[(zl.index >= a) & (zl.index <= c)]; old, new = P("1980-01", "1989-12"), P("1990-01", "2026-10")  # noqa: E731
    if len(old) < 40:
        v = "判唔到（1980–1989 合資格月份太少）"; tw = float("nan")
    else:
        tw = welch(old, new); v = "支持指數機制（1980 年代有月底拍賣但冇月尾效應）" if (old.mean() >= new.mean() / 2 and tw >= 2) else ("支持拍賣回落（1980 年代一樣有）" if old.mean() <= new.mean() / 2 else "未能判斷")
    out = ["# #1615：1980 年代有月底拍賣但未有債券指數基金——有冇月尾效應", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；只計「有 2／5／7 年期拍賣喺倒數第 6 個交易日或之後」嘅月份；z＝最後 3 日 10 年期孳息變動標準化；只讀研究", "",
           "| 期間 | 合資格月數 | z 平均（t） | 原始變動（基點） |", "|---|---|---|---|"]
    for lab, a, c in (("1980–1989", "1980-01", "1989-12"), ("其中 1980–1985", "1980-01", "1985-12"), ("其中 1986–1989", "1986-01", "1989-12"), ("1990–2026", "1990-01", "2026-10")):
        x = P(a, c); r = wl[(wl.index >= a) & (wl.index <= c)]; out.append(f"| {lab} | {len(x)} | {x.mean():+.3f}（t {ts(x):+.2f}） | {100 * r.mean():+.2f} |")
    out += ["", f"- 1980–1989 對 1990–2026：Welch t {tw:+.2f}；判決：**{v}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
