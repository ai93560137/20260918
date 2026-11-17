"""[IDEAS #11042] 假設 R43：「國家隊」ETF 異常成交——510300 跌市日成交暴增之後 A 股偏強。規格同門檻以 IDEAS 預先登記為準（11-17 12:20 UTC），只測一次。
用法：python3 research/strategy_search/natvol_11042.py → NATVOL_11042.md"""
import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H  # noqa: E402

OUT = os.path.join(HERE, "NATVOL_11042.md")
START, END, COST, HOLD, SPLIT = "2013-01-01", "2026-10-31", 0.0020, 10, "2020-01-01"


def etf_vol():
    H.fetch("510300.SS"); r = json.load(open("/tmp/ydiv_510300.SS.json"))["chart"]["result"][0]
    day = lambda t: pd.Timestamp(dt.datetime.fromtimestamp(int(t), H.HK).date())  # noqa: E731
    q = r["indicators"]["quote"][0]; d = pd.DataFrame({"c": q["close"], "v": q["volume"]}, index=[day(t) for t in r["timestamp"]]).dropna()
    return d[~d.index.duplicated()]


def events(d, up=False):
    d = d.copy(); d["ratio"] = d.v / d.v.rolling(60).median().shift(1); d["r"] = d.c.pct_change()
    cand = d[(d.ratio >= 3) & ((d.r > 0) if up else (d.r < 0)) & (d.index >= START) & (d.index <= END)]; out, last = [], None; idx = list(d.index)
    for t in cand.index:
        if last is not None and idx.index(t) - idx.index(last) <= 10:
            continue
        out.append(t); last = t
    return out


def outcome(ev, px):
    rows = []
    for t in ev:
        k = px.index.searchsorted(t, side="right")   # 事件日之後第一個交易日
        if k + HOLD >= len(px):
            continue
        rows.append((t, px.iloc[k + HOLD] / px.iloc[k] - 1 - COST))
    return pd.Series(dict(rows), dtype=float)


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    d = etf_vol(); hk, _ = H.fetch("3188.HK"); ev = events(d); evu = events(d, up=True)
    X = outcome(ev, hk); XU = outcome(evu, hk); XA = outcome(ev, d.c); a, b = X[X.index < SPLIT], X[X.index >= SPLIT]
    l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    c1 = len(X) >= 20 and X.mean() > 0 and ts(X) >= 2.5; c2 = len(a) and len(b) and a.mean() > 0 and b.mean() > 0; c3 = l3.sum() > 0 and (len(l12) == 0 or l12.sum() >= 0); c4 = X.mean() > XU.mean()
    ok = bool(c1 and c2 and c3 and c4)
    out = ["# #11042：假設 R43 「國家隊」ETF 異常成交 → A 股偏強", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；事件＝510300.SS 成交量 ≥ 之前 60 日中位數 3 倍而且當日跌；翌日 3188.HK 收市入、持 {HOLD} 日；扣 0.20%；{START[:7]}–{END[:7]}；只讀研究，只測一次", "",
           "| 組 | 次數 | 每次淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**跌市事件（3188.HK）**", X), ("前半（–2019）", a), ("後半（2020 起）", b), ("最近 3 年", l3), ("最近 12 個月", l12), ("對照：升市事件（3188.HK）", XU), ("只報：跌市事件（510300 本身）", XA)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean()) if len(x) else '—'} | {ts(x):+.2f} | {100 * (x > 0).mean() if len(x) else 0:.0f}% | {pc(x.sum())} |")
    out += ["", "- 事件日（淨回報）：" + "、".join(f"{t:%Y-%m-%d} {pc(v)}" for t, v in X.items()),
            f"- (1) ≥ 20 次、淨 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 近年：{'✓' if c3 else '✗'}；(4) 高過升市對照：{'✓' if c4 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
