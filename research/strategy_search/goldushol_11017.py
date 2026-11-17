"""[IDEAS #11017] 假設 R18：美國休市日黃金偏強（主導市場放假）。規格同門檻以 IDEAS 預先登記為準（11-16 23:45 UTC），只測一次。
用法：python3 research/strategy_search/goldushol_11017.py → GOLDUSHOL_11017.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402

OUT = os.path.join(HERE, "GOLDUSHOL_11017.md")
END = os.environ.get("OBS_END", "2026-10-31")   # 預設＝原報告終點（可重現）；前向影子用環境變數 OBS_END 延長
MD = os.path.join(HERE, "..", "macro_data")
COST = 0.00025


def stooq(n):
    s = pd.read_csv(os.path.join(MD, f"stooq_{n}_d.csv"), parse_dates=["Date"]).set_index("Date").Close
    s = s[(s.index >= "1989-12-01") & (s.index <= END)]; s = s[s.index.dayofweek < 5]
    return s.pct_change().where(lambda r: r.abs() < 0.2).dropna()


def welch(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    t, c = DR.load("^GSPC"); us = set(pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize())
    G, S = stooq("xauusd"), stooq("xagusd")
    G = G[G.index >= "1990-01-01"]; S = S[S.index >= "1990-01-01"]
    hol = pd.Series([d not in us for d in G.index], index=G.index); holS = pd.Series([d not in us for d in S.index], index=S.index)
    H, O = G[hol], G[~hol]
    a = (H[H.index < "2008-01-01"].mean() - O[O.index < "2008-01-01"].mean()); b = (H[H.index >= "2008-01-01"].mean() - O[O.index >= "2008-01-01"].mean())
    dS = S[holS].mean() - S[~holS].mean()
    net = H - COST; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    tw = welch(H, O)
    c1 = H.mean() - O.mean() > 0 and tw >= 2.5; c2 = a > 0 and b > 0 and b >= 0.8 * a; c3 = dS > 0; c4 = l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4
    nxt = G.shift(-1)[hol].dropna()
    out = ["# #11017：假設 R18 美國休市日黃金偏強", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Stooq 黃金／白銀現貨日線；美國休市日＝有黃金報價而 ^GSPC 冇開市嘅平日；1990-01–2026-10；只讀研究，只測一次", "",
           "| 組 | 日數 | 平均 | t |", "|---|---|---|---|",
           f"| 美國休市日 | {len(H)} | {pc(H.mean())} | {ts(H):+.2f} |", f"| 其他平日 | {len(O)} | {pc(O.mean())} | {ts(O):+.2f} |",
           f"| 差 | | {pc(H.mean() - O.mean())} | Welch {tw:+.2f} |", f"| 前半 1990–2007 差 | | {pc(a)} | |", f"| 後半 2008–2026 差 | | {pc(b)} | |",
           f"| 白銀差（跨市場） | {int(holS.sum())} | {pc(dS)} | Welch {welch(S[holS], S[~holS]):+.2f} |", "",
           f"- 交易版（扣 0.025%）：最近 3 年 {pc(l3.sum())}（{len(l3)}）；最近 12 個月 {pc(l12.sum())}（{len(l12)}）",
           f"- 只報：美國重開第一日黃金 {pc(nxt.mean())}（t {ts(nxt):+.2f}）",
           f"- (1) {'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 白銀：{'✓' if c3 else '✗'}；(4) 最近 3 年／12 個月：{'✓' if c4 else '✗'}",
           "- 按假期月份平均：" + "、".join(f"{m}月 {pc(g.mean())}（{len(g)}）" for m, g in H.groupby(H.index.month)), "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
