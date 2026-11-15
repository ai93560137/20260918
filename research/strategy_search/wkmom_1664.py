"""[IDEAS #1664] 假設 H77：加密貨幣「週末動量」。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/wkmom_1664.py → WKMOM_1664.md"""
import datetime as dt
import json
import os
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "WKMOM_1664.md")
COST, THR = 0.0006, 0.01


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def daily(tk):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}?period1=1400000000&period2=1793000000&interval=1d"
    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["chart"]["result"][0]
    s = pd.Series(j["indicators"]["quote"][0]["close"], index=pd.to_datetime(j["timestamp"], unit="s").normalize()).dropna(); s = s[~s.index.duplicated()]; s = s[s.index <= "2026-10-31"]
    r = np.log(s).diff().dropna(); return r[r.abs() < 0.6]     # 標籤日 D 嘅回報＝D 00:00 → D+1 00:00 UTC（Yahoo 加密貨幣日線收市＝翌日 00:00）


def table(r, dow):
    """dow＝目標日星期幾（0＝星期一）；訊號＝之前兩個日曆日回報合計。"""
    full = r.reindex(pd.date_range(r.index[0], r.index[-1])); sig = full.shift(1) + full.shift(2); J = pd.DataFrame({"s": sig, "m": full}).dropna(); J = J[J.index.dayofweek == dow]; mu = J.m.mean(); J = J[J.s.abs() >= THR]
    J["x"] = np.sign(J.s) * J.m; J["e"] = np.sign(J.s) * (J.m - mu); return J


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1664：假設 H77 加密貨幣「週末動量」", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線（UTC 00:00 收市）；W＝星期六＋星期日；M＝星期一；策略＝sign(W)×M，只做 |W| ≥ 1%；成本 {100 * COST:.2f}%；只讀研究", "",
           "| 幣 | 期間 | 週末數 | 順勢 M（t） | 勝率 | 超額（t） | 扣成本（t） | W 升後 M／W 跌後 M |", "|---|---|---|---|---|---|---|---|"]
    V, R = {}, {}
    for n, tk in (("比特幣", "BTC-USD"), ("以太幣", "ETH-USD")):
        r = daily(tk); R[n] = r; J = table(r, 0); V[n] = J
        for lab, lo, hi in (("全期", "2014", "2027"), ("2014–2017", "2014", "2018"), ("2018–2021", "2018", "2022"), ("2022–2023", "2022", "2024"), ("2024–2026", "2024", "2027"), ("最近 2 年", "2024-11", "2027")):
            q = J[(J.index >= lo) & (J.index < hi)]
            if len(q) < 25:
                continue
            out.append(f"| {n} | {lab} | {len(q)} | {pc(q.x.mean())}（{ts(q.x):+.2f}） | {100 * (q.x > 0).mean():.0f}% | {pc(q.e.mean())}（{ts(q.e):+.2f}） | {pc(q.x.mean() - COST)}（{ts(q.x - COST):+.2f}） | {pc(q.m[q.s > 0].mean())}／{pc(q.m[q.s < 0].mean())} |")
    out += ["", "| 幣 | 目標日 | 次數 | 「前兩日 → 當日」順勢（t） |", "|---|---|---|---|"]; oth = {}
    for n in V:
        for d in range(7):
            q = table(R[n], d); oth[(n, d)] = q.x.mean(); out.append(f"| {n} | 星期{'一二三四五六日'[d]} | {len(q)} | {pc(q.x.mean())}（{ts(q.x):+.2f}） |")
    B, E = V["比特幣"], V["以太幣"]; a = B[B.index < "2018"].x; l2 = B[B.index >= "2024-11"].x; sup = B.x.mean() > 0 and ts(B.x) >= 3 and a.mean() > 0 and E.x.mean() > 0 and ts(E.x) >= 2; exc = ts(B.e) >= 2.5
    spec = oth[("比特幣", 0)] > np.mean([oth[("比特幣", d)] for d in range(1, 5)]); strg = B[B.index >= "2024"].x.mean() >= B[B.index < "2024"].x.mean(); mon = sup and exc and (B.x - COST).mean() > 0 and ts(B.x - COST) >= 2 and (l2 - COST).mean() > 0
    out += ["", f"- 支持 {'✓' if sup else '✗'}；超額 {'✓' if exc else '✗'}；週末專有 {'✓' if spec else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}",
            f"- 判決：**{'✅ 有發現（只出影子提案）' if (mon and spec) else ('部分支持' if sup else ('❌ 證偽' if B.x.mean() <= 0 else '❌ 冇發現'))}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
