"""[IDEAS #11010] 假設 R11：日本財年／半年結算前日圓回流——3 月、9 月最後 15 個營業日 USDJPY 偏弱。
規格同門檻以 IDEAS 預先登記為準（11-16 22:05 UTC），只測一次。
用法：python3 research/strategy_search/jpyfye_11010.py → JPYFYE_11010.md"""
import datetime as dt
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "JPYFYE_11010.md")
MD = os.path.join(HERE, "..", "macro_data")
COST = 0.00008


def fred(code):
    s = pd.read_csv(os.path.join(MD, f"fred_{code}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna()
    s.index = pd.to_datetime(s.index); return s[s.index <= "2026-10-31"]


def ts(x):
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else float("nan")


def welch(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def last15(px):
    r = np.log(px).diff().dropna(); m = r.index.to_period("M")
    w = r.groupby(m).apply(lambda g: g.iloc[-15:].sum() if len(g) >= 15 else np.nan).dropna()
    a10 = r.groupby(m).apply(lambda g: g.iloc[:10].sum() if len(g) >= 10 else np.nan).dropna()
    return w[w.index <= pd.Period("2026-09", "M")], a10


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    jp = fred("DEXJPUS"); eu = fred("DEXUSEU"); au = fred("DEXUSAL")
    W, A10 = last15(jp)
    fy = W.index.month.isin([3, 9]); X, C = W[fy], W[~fy]
    a, b = X[X.index.year < 1999], X[X.index.year >= 1999]
    cross = {}
    for n, px in (("EURJPY", (jp * eu).dropna()), ("AUDJPY", (jp * au).dropna())):
        w, _ = last15(px); cross[n] = w[w.index.month.isin([3, 9])]
    net = -X - COST; l3, l12 = net[net.index.year >= 2024], net[net.index >= pd.Period("2025-11", "M")]
    tw = welch(X, C)
    c1 = X.mean() < 0 and ts(X) <= -2.5; c2 = tw <= -2.0; c3 = a.mean() < 0 and b.mean() < 0 and abs(b.mean()) >= 0.8 * abs(a.mean())
    c4 = all(v.mean() < 0 for v in cross.values()); c5 = l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4 and c5
    apr = A10[A10.index.month == 4]
    out = ["# #11010：假設 R11 日本財年／半年結算前日圓回流（3 月、9 月最後 15 個營業日）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED DEXJPUS 每日；1971-01–2026-09；USDJPY 對數回報（負＝日圓升）；只讀研究，只測一次", "",
           "| 組 | 次數 | 平均 | t |", "|---|---|---|---|",
           f"| 3 月＋9 月窗 W | {len(X)} | {pc(X.mean())} | {ts(X):+.2f} |", f"| 其他月份同窗 | {len(C)} | {pc(C.mean())} | {ts(C):+.2f} |",
           f"| 差 | | {pc(X.mean() - C.mean())} | Welch {tw:+.2f} |",
           f"| 前半 1971–1998 | {len(a)} | {pc(a.mean())} | {ts(a):+.2f} |", f"| 後半 1999–2026 | {len(b)} | {pc(b.mean())} | {ts(b):+.2f} |",
           f"| 只 3 月 | {int((X.index.month == 3).sum())} | {pc(X[X.index.month == 3].mean())} | {ts(X[X.index.month == 3]):+.2f} |",
           f"| 只 9 月 | {int((X.index.month == 9).sum())} | {pc(X[X.index.month == 9].mean())} | {ts(X[X.index.month == 9]):+.2f} |", "",
           "- 跨市場：" + "、".join(f"{k} {pc(v.mean())}（t {ts(v):+.2f}，{len(v)} 次）" for k, v in cross.items()),
           f"- 交易版（做空 USDJPY，扣 0.008%）：每次淨 {pc(net.mean())}；最近 3 年 {pc(l3.sum())}（{len(l3)}）；最近 12 個月 {pc(l12.sum())}（{len(l12)}）",
           f"- 只報：4 月頭 10 日 USDJPY {pc(apr.mean())}（t {ts(apr):+.2f}）",
           f"- (1) {'✓' if c1 else '✗'}；(2) {'✓' if c2 else '✗'}；(3) 前後半：{'✓' if c3 else '✗'}；(4) 跨市場：{'✓' if c4 else '✗'}；(5) 最近 3 年／12 個月：{'✓' if c5 else '✗'}",
           "- 逐年（3 月／9 月）近 10 年：" + "、".join(f"{p} {pc(v)}" for p, v in X[X.index.year >= 2017].items()), "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
