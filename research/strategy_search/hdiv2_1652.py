"""[IDEAS #1652] 假設 H65：高息港股除淨前 10 日跑贏恒指——用未睇過嘅 30 隻股票驗證。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hdiv2_1652.py → HDIV2_1652.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H  # noqa: E402

OUT = os.path.join(HERE, "HDIV2_1652.md")
NEW = ["0005", "2388", "0019", "0083", "0017", "0004", "0101", "1038", "1113", "0267", "0836", "0902", "0991", "1171", "1919", "0914", "2328", "1339", "1658", "1988", "6818", "3618", "0144", "0177", "0576", "0548", "0390", "1186", "1800", "0270"]
COST = 0.0045
ts = H.ts


def raw_pre(codes):
    rows = []
    for code in codes:
        try:
            c, dv = H.fetch(code + ".HK")
        except Exception:  # noqa: BLE001
            continue
        r = c.pct_change().dropna(); idx = r.index
        for d, amt in dv.items():
            k = idx.searchsorted(d)
            if k < len(idx) and idx[k] == d and k >= 11 and amt / c.iloc[c.index.searchsorted(d) - 1] >= 0.01 and d >= pd.Timestamp("2008-01-01") and d <= pd.Timestamp("2026-10-15") and r.iloc[k - 10:k].abs().max() <= 0.3:
                rows.append((d, float(r.iloc[k - 10:k].sum())))
    return pd.DataFrame(rows, columns=["d", "raw"]).groupby("d").raw.mean()


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    hc, _ = H.fetch("^HSI"); hsi = hc.pct_change(); E = H.events(NEW, hsi); P = E.groupby("d").pre.mean().sort_index(); Q = E.groupby("d").post.mean().sort_index(); raw = raw_pre(NEW)
    a, b, c3 = P[P.index < "2017-01-01"], P[P.index >= "2017-01-01"], P[P.index >= "2022-01-01"]; sup = P.mean() > 0 and ts(P) >= 3 and a.mean() > 0 and b.mean() > 0; keep = b.mean() >= 0.75 * a.mean(); n = P - COST; mon = sup and n.mean() > 0 and ts(n) >= 2 and (c3 - COST).mean() > 0
    out = ["# #1652：假設 H65 高息港股除淨前 10 日跑贏恒指——未睇過嘅 30 隻股票", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線同派息記錄；{len(E)} 次派息、{E.code.nunique()} 隻股票、{len(P)} 個除淨日（按日聚類）；超額＝個股 − 恒指；只讀研究", "",
           "| 期間 | 除淨日數 | 前窗超額（t） | 為正 | 後窗超額（t） | 前窗原始回報（t） |", "|---|---|---|---|---|---|"]
    for lab, lo, hi in (("2008–2026", "2008-01-01", "2026-12-31"), ("2008–2016", "2008-01-01", "2016-12-31"), ("2017–2026", "2017-01-01", "2026-12-31"), ("2022–2026", "2022-01-01", "2026-12-31")):
        x = P[(P.index >= lo) & (P.index <= hi)]; y = Q[(Q.index >= lo) & (Q.index <= hi)]; z = raw[(raw.index >= lo) & (raw.index <= hi)]
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())}（{ts(x):+.2f}） | {100 * (x > 0).mean():.0f}% | {pc(y.mean())}（{ts(y):+.2f}） | {pc(z.mean())}（{ts(z):+.2f}） |")
    out += ["", f"- 支持 {'✓' if sup else '✗'}；冇減弱 {'✓' if keep else '✗'}（2017 後 ÷ 之前＝{b.mean() / a.mean():.2f}）；賺錢 {'✓' if mon else '✗'}（扣 0.45%：超額淨 {pc(n.mean())}，t {ts(n):+.2f}；2022 後 {pc((c3 - COST).mean())}）",
            f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and keep and mon) else ('✅ 統計上支持，賺錢未過' if sup else ('❌ 證偽' if P.mean() <= 0 else '未能判斷'))}**",
            "- 逐年前窗超額：" + "、".join(f"{y_} {100 * x.mean():+.1f}%〔{len(x)}〕" for y_, x in P.groupby(P.index.year)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
