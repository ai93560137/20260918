"""[IDEAS #1702] 假設 H115：比特幣星期一紐約 8:00–12:00（上市公司公佈買幣）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/btcmon_1702.py → BTCMON_1702.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402


def main():
    s = SC.load("BTCUSD"); s = s[(s.index >= "2020-01-01") & (s.index <= "2026-10-31 23:00")]; ny = s.index.tz_convert("America/New_York"); df = pd.DataFrame({"r": s.values, "h": ny.hour, "d": ny.normalize().tz_localize(None)})
    g = df[df.h.isin([8, 9, 10, 11])].groupby("d"); M = g.r.sum()[g.r.count() == 4]; h8 = df[df.h == 8].set_index("d").r; w = pd.Series(M.index.dayofweek, index=M.index)
    ts = lambda x: float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))); we = lambda a, b: float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))); pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    new = M.index >= "2024-11-01"; a, old, oth = M[new & (w == 0)], M[~new & (w == 0)], M[new & (w > 0) & (w < 5)]; sup = abs(ts(a)) >= 3 and abs(we(a, old)) >= 2.5 and abs(we(a, oth)) >= 2; n = np.sign(a.mean()) * a - 0.0006
    out = ["# #1702：假設 H115 比特幣星期一紐約 8:00–12:00", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy BTCUSD 每小時；M＝星期一紐約 8–12 點合計；只讀研究", "", "| | 平均（t，次數） |", "|---|---|",
           f"| 2024-11 起星期一 | {pc(a.mean())}（{ts(a):+.2f}，{len(a)}） |", f"| 2020-01–2024-10 星期一 | {pc(old.mean())}（{ts(old):+.2f}，{len(old)}） |", f"| 2024-11 起星期二至五 | {pc(oth.mean())}（{ts(oth):+.2f}，{len(oth)}） |",
           f"| 2024-11 起星期一 8–9 點 | {pc(h8.reindex(a.index).mean())}（{ts(h8.reindex(a.index).dropna()):+.2f}） |", "", f"- 對比之前星期一 Welch t {we(a, old):+.2f}；對比同期其他平日 {we(a, oth):+.2f}；按方向扣成本 {pc(n.mean())}（t {ts(n):+.2f}）", f"- 判決：**{'✅ 有線索' if sup else '❌ 冇發現'}**", ""]
    open(os.path.join(HERE, "BTCMON_1702.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
