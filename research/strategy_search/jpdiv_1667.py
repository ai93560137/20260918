"""[IDEAS #1667] 假設 H80：日本高息股除權前 10 日跑贏大市。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/jpdiv_1667.py → JPDIV_1667.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H  # noqa: E402

OUT = os.path.join(HERE, "JPDIV_1667.md")
JP = ["8306", "8316", "8411", "9432", "9433", "9434", "2914", "8058", "8031", "8001", "8002", "8053", "5401", "4502", "7203", "7267", "8766", "8725", "8750", "1605", "5020", "9101", "9104", "9107", "4503", "7751", "2503", "5108", "8591", "8604", "6178", "7182", "8308", "8309"]
COST = 0.0020
ts = H.ts


def events(codes, sfx, bench):
    rows = []
    for code in codes:
        try:
            c, dv = H.fetch(code + sfx)
        except Exception as exc:  # noqa: BLE001
            print("冇數據", code, str(exc)[:50]); continue
        raw = c.pct_change(); x = (raw - bench.reindex(c.index)).dropna(); idx = x.index
        for d, amt in dv.items():
            k = idx.searchsorted(d)
            if k >= len(idx) or idx[k] != d or k < 11 or k + 10 >= len(idx) or d < pd.Timestamp("2008-01-01") or d > pd.Timestamp("2026-10-15") or amt / c.iloc[c.index.searchsorted(d) - 1] < 0.01:
                continue
            pre, post = x.iloc[k - 10:k], x.iloc[k + 1:k + 11]
            if pre.abs().max() > 0.3 or post.abs().max() > 0.3:
                continue
            rows.append((d, code, float(pre.sum()), float(post.sum()), float(raw.reindex(idx).iloc[k - 10:k].sum())))
    return pd.DataFrame(rows, columns=["d", "code", "pre", "post", "raw"])


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    bc, _ = H.fetch("^N225"); E = events(JP, ".T", bc.pct_change()); g = E.groupby("d"); P, Q, R, N = g.pre.mean().sort_index(), g.post.mean().sort_index(), g.raw.mean().sort_index(), g.code.count()
    big = N[N >= 5].index      # 主要除權日（最少 5 隻同日）
    out = ["# #1667：假設 H80 日本高息股除權前 10 日跑贏日經", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線同派息記錄；{len(E)} 次派息、{E.code.nunique()} 隻股票、{len(P)} 個除權日（按日聚類；其中 {len(big)} 個日子有 ≥ 5 隻同日除權）；超額＝個股 − 日經 225；只讀研究", "",
           "| 期間 | 除權日數 | 前窗超額（t） | 為正 | 後窗超額（t） | 前窗原始回報（t） |", "|---|---|---|---|---|---|"]
    for lab, lo, hi in (("2008–2026", "2008", "2027"), ("2008–2016", "2008", "2017"), ("2017–2026", "2017", "2027"), ("2008–2023", "2008", "2024"), ("2024–2026（新 NISA）", "2024", "2027"), ("2022–2026", "2022", "2027")):
        m = (P.index >= lo) & (P.index < hi); x, y, z = P[m], Q[m], R[m]
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())}（{ts(x):+.2f}） | {100 * (x > 0).mean():.0f}% | {pc(y.mean())}（{ts(y):+.2f}） | {pc(z.mean())}（{ts(z):+.2f}） |")
    a, b, pre24, n24, c22 = P[P.index < "2017"], P[P.index >= "2017"], P[P.index < "2024"], P[P.index >= "2024"], P[P.index >= "2022"]
    sup = P.mean() > 0 and ts(P) >= 3 and a.mean() > 0 and b.mean() > 0; strg = n24.mean() >= pre24.mean(); keep = b.mean() >= 0.75 * a.mean(); n = P - COST; mon = sup and n.mean() > 0 and ts(n) >= 2 and (c22 - COST).mean() > 0
    pb = P[P.index.isin(big)]
    out += ["", f"- 只計主要除權日（≥ 5 隻同日）：前窗超額 {pc(pb.mean())}（t {ts(pb):+.2f}，{len(pb)} 日）", f"- 支持 {'✓' if sup else '✗'}；加強（2024 後）{'✓' if strg else '✗'}；冇減弱 {'✓' if keep else '✗'}；賺錢 {'✓' if mon else '✗'}（扣 0.20%：{pc(n.mean())}，t {ts(n):+.2f}；2022 後 {pc((c22 - COST).mean())}）",
            f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and keep and mon) else ('✅ 統計上支持' if sup else ('❌ 證偽' if P.mean() <= 0 else '❌ 冇發現／未能判斷'))}**",
            "- 逐年前窗超額：" + "、".join(f"{y_} {100 * x.mean():+.1f}%〔{len(x)}〕" for y_, x in P.groupby(P.index.year)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
