"""[IDEAS #1734] 假設 H146：南向資金「跌市抄底」——恒指大跌日南向大手淨買入，之後五日有冇反彈。規格同門檻以 IDEAS 預先登記為準（11-16 UTC）。
用法：python3 research/strategy_search/southdip_1734.py → SOUTHDIP_1734.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402

OUT = os.path.join(HERE, "SOUTHDIP_1734.md"); COST = 0.0002


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))) if len(a) > 3 and len(b) > 3 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    F = pd.read_csv(os.path.join(HERE, "..", "macro_data", "eastmoney_southbound_daily.csv"), parse_dates=["date"]).set_index("date"); net = F.sh_net_buy.fillna(0) + F.sz_net_buy.fillna(0)
    S = net / net.abs().rolling(60, min_periods=30).mean().shift(1); c = HR.yahoo_ohlcv("^HSI").c; r = c.pct_change()
    D = pd.DataFrame({"S": S, "r": r, "f1": c.shift(-1) / c - 1, "f5": c.shift(-5) / c - 1, "f10": c.shift(-10) / c - 1}).dropna(); D = D[(D.index >= "2015-01-01") & (D.index <= "2026-10-31")]
    ev = D[D.r <= -0.015]; keep, last = [], None; pos = {d: k for k, d in enumerate(D.index)}
    for d in ev.index:
        if last is None or pos[d] - pos[last] > 5:
            keep.append(d); last = d
    ev = ev.loc[keep]; hi, lo = ev[ev.S > 0.5], ev[ev.S <= 0.5]; h1, h2 = hi[hi.index < "2021-01-01"], hi[hi.index >= "2021-01-01"]; net5 = h2.f5 - COST; l3, l12 = net5[net5.index >= "2023-11-01"], net5[net5.index >= "2025-11-01"]
    ok = hi.f5.mean() > 0 and ts(hi.f5) >= 2.5 and welch(hi.f5, lo.f5) >= 2 and h1.f5.mean() > 0 and h2.f5.mean() > 0 and l3.sum() > 0 and len(l12) > 0 and l12.sum() > 0
    out = ["# #1734：假設 H146 南向跌市抄底——恒指大跌日之後五日", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；事件＝恒指單日跌 ≥ 1.5%（5 日內重疊只取第一個）；2015-01–2026-10 共 {len(ev)} 個事件；高組＝當日南向訊號 S > 0.5；只讀研究", "",
           "| 組別 | 事件數 | 之後 1 日 | **之後 5 日（主）** | 之後 10 日 |", "|---|---|---|---|---|",
           f"| 高組（南向大手淨買入） | {len(hi)} | {pc(hi.f1.mean())}（t {ts(hi.f1):+.2f}） | {pc(hi.f5.mean())}（t {ts(hi.f5):+.2f}） | {pc(hi.f10.mean())}（t {ts(hi.f10):+.2f}） |",
           f"| 低組 | {len(lo)} | {pc(lo.f1.mean())}（t {ts(lo.f1):+.2f}） | {pc(lo.f5.mean())}（t {ts(lo.f5):+.2f}） | {pc(lo.f10.mean())}（t {ts(lo.f10):+.2f}） |",
           f"| 全部交易日（參考） | {len(D)} | {pc(D.f1.mean())} | {pc(D.f5.mean())} | {pc(D.f10.mean())} |",
           "", f"- 高組減低組（5 日）：{pc(hi.f5.mean() - lo.f5.mean())}（t {welch(hi.f5, lo.f5):+.2f}）", f"- 高組前半 2015–2020：{pc(h1.f5.mean())}（{len(h1)} 次）；後半 2021–2026：{pc(h2.f5.mean())}（{len(h2)} 次，t {ts(h2.f5):+.2f}）",
           f"- 後半高組扣成本：最近 3 年合計 {pc(l3.sum())}（{len(l3)} 次）；最近 12 個月 {pc(l12.sum())}（{len(l12)} 次）", f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
