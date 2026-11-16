"""[IDEAS #11004] 假設 R5：黃金秋季效應（9 月、11 月偏升；Baur 2013）發表後樣本外驗證。規格同門檻以 IDEAS 預先登記為準（11-16 UTC），只測一次。
用法：python3 research/strategy_search/goldautumn_11004.py → GOLDAUTUMN_11004.md"""
import datetime as dt
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "GOLDAUTUMN_11004.md")
SRC = os.path.join(HERE, "..", "macro_data", "stooq_xauusd_d.csv")
COST = 0.00025


def ts(x):
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else float("nan")


def welch(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    d = pd.read_csv(SRC, parse_dates=["Date"]).set_index("Date").Close
    d = d[d.index <= "2026-10-31"]
    m = d.resample("ME").last().pct_change().dropna()
    m = m[m.index >= "1975-01-01"]
    aut = m.index.month.isin([9, 11])
    seg = {"1975–1980（只報）": (m.index < "1981-01-01"), "發表前 1981–2010": (m.index >= "1981-01-01") & (m.index < "2011-01-01"),
           "樣本外 2011–2026-10": m.index >= "2011-01-01"}
    out = ["# #11004：假設 R5 黃金秋季效應（9 月、11 月）發表後樣本外", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；XAUUSD 日線（Stooq）月尾收市；只讀研究，只測一次", "",
           "| 段 | 秋季月平均（n） | 其他月平均（n） | 差 | Welch t | 9 月 | 11 月 |", "|---|---|---|---|---|---|---|"]
    dif = {}
    for k, s in seg.items():
        a, b = m[s & aut], m[s & ~aut]; dif[k] = a.mean() - b.mean()
        out.append(f"| {k} | {pc(a.mean())}（{len(a)}） | {pc(b.mean())}（{len(b)}） | {pc(dif[k])} | {welch(a, b):+.2f} | {pc(m[s & (m.index.month == 9)].mean())} | {pc(m[s & (m.index.month == 11)].mean())} |")
    o = seg["樣本外 2011–2026-10"]; a, b = m[o & aut], m[o & ~aut]; tw = welch(a, b)
    net = a - COST; l3 = net[(net.index >= "2023-01-01") & (net.index < "2026-01-01")]; l12 = net[net.index >= "2025-11-01"]
    c1 = dif["樣本外 2011–2026-10"] > 0 and tw >= 2.0
    c2 = dif["樣本外 2011–2026-10"] >= 0.5 * dif["發表前 1981–2010"]
    c3 = net.mean() > 0 and l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3
    out += ["", f"- (1) 樣本外差 > 0、Welch t ≥ 2.0：{'✓' if c1 else '✗'}（t {tw:+.2f}）",
            f"- (2) 樣本外差 ≥ 發表前一半（{pc(0.5 * dif['發表前 1981–2010'])}）：{'✓' if c2 else '✗'}",
            f"- (3) 交易版樣本外每次淨 {pc(net.mean())}（t {ts(net):+.2f}，{len(net)} 個月，{100 * (net > 0).mean():.0f}% 為正）；最近 3 年 {pc(l3.sum())}（{len(l3)}）；最近 12 個月 {pc(l12.sum())}（{len(l12)}）：{'✓' if c3 else '✗'}",
            "- 樣本外逐次：" + "、".join(f"{x:%Y-%m} {pc(v)}" for x, v in a.items()), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
