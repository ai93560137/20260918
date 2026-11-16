"""[IDEAS #1722] 假設 H135：日本企業回購創新高 → 日經日間（開市→收市）回報。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/jpintraday_1722.py → JPINTRADAY_1722.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402

OUT = os.path.join(HERE, "JPINTRADAY_1722.md"); COST = 0.0002


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    px = HR.yahoo_ohlcv("1321.T"); px = px[(px.o > 0) & (px.c > 0) & (px.index >= "2010-01-01") & (px.index <= "2026-10-31")]
    intr = (px.c / px.o - 1); ov = (px.o / px.c.shift(1) - 1).dropna(); intr = intr[intr.abs() < 0.12]; ov = ov[ov.abs() < 0.12]
    a, b = intr[intr.index < "2023-01-01"], intr[intr.index >= "2023-01-01"]; w = (b.mean() - a.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b)); net = b - COST
    l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]; sh = net.mean() / net.std() * np.sqrt(245)
    ok = b.mean() > 0 and ts(b) >= 3 and w >= 2 and l3.sum() > 0 and l12.sum() > 0 and sh >= 0.7
    out = ["# #1722：假設 H135 日本回購 → 日經日間（開市→收市）回報", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；1321.T（日經 225 ETF）真實開市／收市價；只讀研究", "",
           "| | 2010–2022（t，日數） | 2023 起（t，日數） | 差（兩樣本 t） |", "|---|---|---|---|",
           f"| **日間 開市→收市（主）** | {pc(a.mean())}（{ts(a):+.2f}，{len(a)}） | {pc(b.mean())}（{ts(b):+.2f}，{len(b)}） | {pc(b.mean() - a.mean())}（{w:+.2f}） |",
           f"| 隔夜 收市→開市（只報） | {pc(ov[ov.index < '2023-01-01'].mean())}（{ts(ov[ov.index < '2023-01-01']):+.2f}） | {pc(ov[ov.index >= '2023-01-01'].mean())}（{ts(ov[ov.index >= '2023-01-01']):+.2f}） | |",
           "", f"- 2023 起扣成本：每日 {pc(net.mean())}，年化 Sharpe {sh:.2f}；最近 3 年合計 {pc(l3.sum())}、最近 12 個月 {pc(l12.sum())}",
           "- 日間按年平均：" + "、".join(f"{y} {pc(g.mean())}" for y, g in intr.groupby(intr.index.year)), "- 隔夜按年平均：" + "、".join(f"{y} {pc(g.mean())}" for y, g in ov.groupby(ov.index.year)),
           f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
