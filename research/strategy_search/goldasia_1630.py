"""[IDEAS #1630] 假設 H45：黃金升幅愈來愈集中喺亞洲時段（香港 08–16 點）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/goldasia_1630.py → GOLDASIA_1630.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "GOLDASIA_1630.md")
COST = 0.00025


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 30 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def sh(x):
    return float(x.mean() / x.std() * np.sqrt(252))


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    s = SC.load("XAUUSD"); hk = s.index.tz_convert("Asia/Hong_Kong"); ny = s.index.tz_convert("America/New_York"); day = hk.normalize().tz_localize(None)
    asia = (hk.hour >= 8) & (hk.hour < 16); west = (hk.hour >= 16) & ((ny.hour < 17) & (ny.normalize().tz_localize(None) == day))            # 香港 16:00 起，至同一個曆日紐約 17:00
    A = pd.Series(s.values[asia], index=day[asia]).groupby(level=0).sum(); W = pd.Series(s.values[west], index=day[west]).groupby(level=0).sum(); D = pd.DataFrame({"A": A, "W": W}).dropna(); D = D[(D.index.dayofweek < 5) & (D.index <= "2026-10-31")]
    n, o = D[D.index >= "2022-01-01"], D[(D.index >= "2016-01-01") & (D.index < "2022-01-01")]; share = n.A.sum() / (n.A.sum() + n.W.sum()); tw = welch(n.A, n.W); tg = welch(n.A, o.A)
    sup = n.A.mean() > 0 and ts(n.A) >= 3 and tw >= 2 and share >= 0.7; grow = n.A.mean() > o.A.mean() and tg >= 2; net = n.A - COST; n2 = net[net.index >= "2024-11-01"]; bh = n.A + n.W; mon = sh(net) >= sh(bh) and n2.mean() > 0
    out = ["# #1630：假設 H45 黃金升幅愈來愈集中喺亞洲時段", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy XAUUSD 每小時買入價；亞洲＝香港 08–16 點；歐美＝香港 16:00 → 紐約 17:00；單位：點子（0.01%）／日；只讀研究", "",
           "| 期間 | 日數 | 亞洲時段（t） | 歐美時段（t） | 亞洲佔合計升幅 |", "|---|---|---|---|---|"]
    for lab, x in (("2005–2015", D[D.index < "2016-01-01"]), ("2016–2021", o), ("2022–2026", n), ("2024-11 起", D[D.index >= "2024-11-01"])):
        out.append(f"| {lab} | {len(x)} | {bp(x.A.mean())}（{ts(x.A):+.2f}） | {bp(x.W.mean())}（{ts(x.W):+.2f}） | {100 * x.A.sum() / (x.A.sum() + x.W.sum()):.0f}% |")
    out += ["", f"- 2022–2026：亞洲 − 歐美 Welch t {tw:+.2f}；亞洲 2022–2026 對 2016–2021 Welch t {tg:+.2f}", f"- 支持 {'✓' if sup else '✗'}；加強緊 {'✓' if grow else '✗'}；賺錢 {'✓' if mon else '✗'}（只揸亞洲時段扣成本 Sharpe {sh(net):.2f}、每日 {bp(net.mean())}；同期一直持有〔亞洲＋歐美〕Sharpe {sh(bh):.2f}；最近兩年扣成本 {bp(n2.mean())}） → **{'✅ 有發現' if (sup and mon) else '❌ 冇發現'}**",
            "- 逐年（亞洲／歐美，點子／日）：" + "、".join(f"{y} {1e4 * x.A.mean():+.1f}／{1e4 * x.W.mean():+.1f}" for y, x in D.groupby(D.index.year)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
