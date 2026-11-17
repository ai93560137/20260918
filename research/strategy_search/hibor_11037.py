"""[IDEAS #11037] 假設 R38：港元拆息急升（銀行體系收水）之後恒指偏弱。規格同門檻以 IDEAS 預先登記為準（11-17 12:02 UTC），只測一次。
數據：research/macro_data/hkma_interbank_daily.csv（金管局公開 API）；Yahoo 日線。
用法：python3 research/strategy_search/hibor_11037.py → HIBOR_11037.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H     # noqa: E402  Yahoo 日線
import hkctrl_1661 as HC  # noqa: E402  nw
import premia_1453 as PM  # noqa: E402  完整歷史日線

OUT = os.path.join(HERE, "HIBOR_11037.md")
CSV = os.path.join(HERE, "..", "macro_data", "hkma_interbank_daily.csv")
START, END, SPLIT, TC, THR, N = "2002-03-01", "2026-10-31", "2014-01-01", 0.0010, 0.50, 20


def frame():
    m = pd.read_csv(CSV, parse_dates=["end_of_date"]).set_index("end_of_date").sort_index()
    # 11-17 修正：第一次跑用 hdiv_1651.fetch，寫死由 2007 年先下載，恒指樣本變咗 2007 起（登記係 2002-03 起）；改用完整歷史重跑，門檻冇改
    hsi = PM.series("^HSI"); etf = PM.series("2800.HK")
    d = pd.concat([hsi.rename("h"), etf.rename("e")], axis=1); d = d[d.h.notna()]
    d = d.join(m[["hibor_fixing_1m", "closing_balance"]].astype(float), how="left").ffill(limit=3)
    d["H"] = d.hibor_fixing_1m - d.hibor_fixing_1m.shift(N); d["A"] = d.closing_balance - d.closing_balance.shift(N)
    d["fwd"] = d.h.shift(-N) / d.h - 1; return d[(d.index >= START) & (d.index <= END)]


def slope(d, off=0):
    s = d.iloc[off::N].dropna(subset=["H", "fwd"]); X = np.column_stack([np.ones(len(s)), s.H.values])
    b = np.linalg.lstsq(X, s.fwd.values, rcond=None)[0]; e = s.fwd.values - X @ b
    se = np.sqrt(e.var(ddof=2) / ((s.H - s.H.mean()) ** 2).sum()); return float(b[1]), float(b[1] / se), len(s)


def sh(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(252)) if len(x) > 60 and x.std() > 0 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    d = frame(); b, t, n = slope(d); A, B = d[d.index < SPLIT], d[d.index >= SPLIT]; bA, tA, nA = slope(A); bB, tB, nB = slope(B)
    offs = [slope(d, o)[0] for o in (0, 4, 8, 12, 16)]
    c1 = b < 0 and t <= -2.5 and bA < 0 and bB < 0 and abs(bB) >= 0.8 * abs(bA) and all(x < 0 for x in offs)
    e = d.e.dropna(); r = e.pct_change().dropna(); pos = (d.H.reindex(r.index) < THR).astype(float).shift(1).fillna(1)
    X = pos * r - TC * pos.diff().abs().fillna(0); bb, tt = HC.nw(np.column_stack([np.ones(len(X)), r.values]), X.values, lag=10)
    l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"
    c2 = bb[0] > 0 and X[l3].sum() >= r[l3].sum() and X[l12].sum() >= r[l12].sum()
    dd = d.dropna(subset=["A", "fwd"]); dn, up = dd[dd.A < 0].fwd, dd[dd.A >= 0].fwd; c3 = dn.mean() < up.mean()
    ok = c1 and c2 and c3
    out = ["# #11037：假設 R38 港元拆息急升之後恒指偏弱", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；金管局每日 1 個月 HIBOR 定價、總結餘；H＝HIBOR 20 個交易日變動（百分點）；恒指 Yahoo ^HSI（完整歷史；第一次跑樣本錯咗只得 2007 起，修正後重跑、門檻冇改）；{START[:7]}–{END[:7]}；只讀研究，只測一次", "",
           "## 統計關：之後 20 日恒指回報對 H（每 20 日抽一次，唔重疊）", "", "| 樣本 | 樣本數 | 斜率（每 1 個百分點） | t |", "|---|---|---|---|",
           f"| **全期** | {n} | {pc(b)} | {t:+.2f} |", f"| 前半（–2013） | {nA} | {pc(bA)} | {tA:+.2f} |", f"| 後半（2014 起） | {nB} | {pc(bB)} | {tB:+.2f} |", "",
           "- 五個起點斜率：" + "、".join(pc(x) for x in offs), f"- H ≥ +0.50 嘅日子佔 {100 * (d.H >= THR).mean():.1f}%", "",
           "## 交易關：H ≥ +0.50 就空倉盈富，否則持有（扣 0.10%）", "", "| 版本 | 日數 | 年化 | Sharpe | 最近 3 年合計 | 最近 12 個月合計 |", "|---|---|---|---|---|---|",
           f"| 策略 | {len(X)} | {pc(X.mean() * 252)} | {sh(X):+.2f} | {pc(X[l3].sum())} | {pc(X[l12].sum())} |",
           f"| 一直持有盈富 | {len(r)} | {pc(r.mean() * 252)} | {sh(r):+.2f} | {pc(r[l3].sum())} | {pc(r[l12].sum())} |", "",
           f"- 對持有迴歸：alpha 年化 {pc(bb[0] * 252)}（t {tt[0]:+.2f}）、beta {bb[1]:+.2f}；持倉日佔 {100 * pos.mean():.0f}%",
           f"- 跨訊號：總結餘 20 日收縮嘅日子之後 20 日恒指平均 {pc(dn.mean())}（{len(dn)} 日），增加或者不變 {pc(up.mean())}（{len(up)} 日）", "",
           f"- 統計關：{'✓' if c1 else '✗'}；交易關：{'✓' if c2 else '✗'}；跨訊號：{'✓' if c3 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
