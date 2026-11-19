"""[IDEAS #1663] 假設 H76：比特幣「CME 缺口回補」。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/btcgap_1663.py → BTCGAP_1663.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "BTCGAP_1663.md")
COST, THR = 0.0006, 0.01


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    b = SC.load("BTCUSD"); b = b[(b.index >= "2018-01-01") & (b.index <= "2026-10-31 23:00")]; t0 = b.index - pd.Timedelta(hours=21); wk = t0.tz_localize(None).to_period("W-THU"); off = (t0.dayofweek - 4) % 7 * 24 + t0.hour   # 由星期五 21:00 起計嘅鐘數
    df = pd.DataFrame({"r": b.values, "w": wk, "o": off}); W = df[df.o < 49].groupby("w").r.sum(); cw = df[df.o < 49].groupby("w").r.count(); F1 = df[(df.o >= 49) & (df.o < 72)].groupby("w").r.sum(); c1 = df[(df.o >= 49) & (df.o < 72)].groupby("w").r.count()
    F5 = df[df.o >= 49].groupby("w").r.sum(); c5 = df[df.o >= 49].groupby("w").r.count(); J = pd.concat([W.rename("W"), F1.rename("F1"), F5.rename("F5"), cw.rename("cw"), c1.rename("c1"), c5.rename("c5")], axis=1).dropna()
    J = J[(J.cw >= 44) & (J.c1 >= 20) & (J.c5 >= 100)]; J.index = J.index.end_time; A = J.copy(); J = J[J.W.abs() >= THR]; J["x1"] = -np.sign(J.W) * J.F1; J["x5"] = -np.sign(J.W) * J.F5
    out = ["# #1663：假設 H76 比特幣「CME 缺口回補」", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy BTCUSD 每小時；W＝星期五 21:00 → 星期日 22:00 UTC；策略＝−sign(W)×之後回報，只做 |W| ≥ 1%（{len(J)}／{len(A)} 個週末）；成本 {100 * COST:.2f}%；只讀研究", "",
           "| 期間 | 週末數 | 反轉 F1（星期一，t） | 勝率 | F1 扣成本（t） | 反轉 F5（成個星期，t） | W 升後 F1／W 跌後 F1 |", "|---|---|---|---|---|---|---|"]
    for lab, lo, hi in (("2018–2026", "2018", "2027"), ("2018–2021", "2018", "2022"), ("2022–2026", "2022", "2027"), ("2024–2026（現貨 ETF 之後）", "2024", "2027"), ("最近 2 年", "2024-11", "2027")):
        q = J[(J.index >= lo) & (J.index < hi)]
        out.append(f"| {lab} | {len(q)} | {pc(q.x1.mean())}（{ts(q.x1):+.2f}） | {100 * (q.x1 > 0).mean():.0f}% | {pc(q.x1.mean() - COST)}（{ts(q.x1 - COST):+.2f}） | {pc(q.x5.mean())}（{ts(q.x5):+.2f}） | {pc(q.F1[q.W > 0].mean())}／{pc(q.F1[q.W < 0].mean())} |")
    a, b2, l2 = J[J.index < "2022"].x1, J[J.index >= "2022"].x1, J[J.index >= "2024-11"].x1; sup = J.x1.mean() > 0 and ts(J.x1) >= 3 and a.mean() > 0 and b2.mean() > 0; strg = b2.mean() >= a.mean(); mon = sup and (J.x1 - COST).mean() > 0 and ts(J.x1 - COST) >= 2 and (l2 - COST).mean() > 0
    rho = float(np.corrcoef(A.W, A.F1)[0, 1]); out += ["", f"- 全部週末 W 同 F1 相關 {rho:+.3f}（{len(A)} 個）；支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}",
            f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and mon) else ('❌ 證偽（順勢 t ≤ −3）' if ts(J.x1) <= -3 else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
