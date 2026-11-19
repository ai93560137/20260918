"""[IDEAS #1732] 假設 H144：南向每日淨買入 → 之後港股回報，近年有冇加強。規格同門檻以 IDEAS 預先登記為準（11-16 UTC）。
數據：research/macro_data/eastmoney_southbound_daily.csv（southflow_fetch.py）。
用法：[HK_K1M_DIR=<快取>] python3 research/strategy_search/southflow_1732.py → SOUTHFLOW_1732.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402

OUT = os.path.join(HERE, "SOUTHFLOW_1732.md"); COST = 0.0002


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def reg(D, y="y"):
    X = np.column_stack([np.ones(len(D)), D.S, D.r0, D.r5]); b = np.linalg.lstsq(X, D[y].values, rcond=None)[0]; e = D[y].values - X @ b
    XtXi = np.linalg.inv(X.T @ X); V = XtXi @ (X.T * e ** 2) @ X @ XtXi; return b[1], b[1] / np.sqrt(V[1, 1])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    F = pd.read_csv(os.path.join(HERE, "..", "macro_data", "eastmoney_southbound_daily.csv"), parse_dates=["date"]).set_index("date"); net = F.sh_net_buy.fillna(0) + F.sz_net_buy.fillna(0)
    S = net / net.abs().rolling(60, min_periods=30).mean().shift(1); px = HR.yahoo_ohlcv("^HSI"); c = px.c; r = c.pct_change()
    D = pd.DataFrame({"S": S, "r0": r, "r5": c.pct_change(5), "y": r.shift(-1)}).dropna(); D = D[(D.index >= "2015-01-01") & (D.index <= "2026-10-31")]; D = D[D.y.abs() < 0.12]
    try:
        import hksolo_1723 as HS
        E = HS.load("2800"); D["ye"] = (E["16:00"].fillna(E["12:00"]) / E["09:30"] - 1).shift(-1).reindex(D.index)
    except Exception:
        D["ye"] = np.nan
    h1, h2 = D[D.index < "2021-01-01"], D[D.index >= "2021-01-01"]; m, l = D[(D.index >= "2021-01-01") & (D.index < "2024-01-01")], D[D.index >= "2024-01-01"]
    (b1, t1), (b2, t2), (bm, tm), (bl, tl), (ba, ta) = reg(h1), reg(h2), reg(m), reg(l), reg(D); sg = np.sign(b1)
    hi = D.S.rolling(250, min_periods=120).quantile(0.8).shift(1); lo = D.S.rolling(250, min_periods=120).quantile(0.2).shift(1); pos = pd.Series(0.0, index=D.index); pos[D.S >= hi] = sg; pos[D.S <= lo] = -sg
    pnl_all = pos * D.y - COST * (pos != 0); p2 = pnl_all[D.index >= "2021-01-01"]; tr = p2[pos[p2.index] != 0]; sh = p2.mean() / p2.std() * np.sqrt(245); l3, l12 = p2[p2.index >= "2023-11-01"], p2[p2.index >= "2025-11-01"]
    ok = abs(t1) >= 2 and np.sign(b2) == sg and abs(t2) >= 2.5 and abs(bl) >= abs(bm) and sh >= 0.7 and l3.sum() > 0 and l12.sum() > 0
    De = D.dropna(subset=["ye"]); be, te = reg(De, "ye") if len(De) > 200 else (float("nan"), float("nan"))
    out = ["# #1732：假設 H144 南向每日淨買入 → 翌日港股回報", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；南向淨買入（滬＋深）÷ 過去 60 日絕對值平均；恒指收市→收市；2015-01–2026-10，{len(D)} 日；只讀研究",
           f"- 訊號同當日恒指回報相關 {D.S.corr(D.r0):+.2f}；一階自相關 {D.S.autocorr(1):+.2f}", "", "| 期間 | S 系數（每 1 倍平均淨買入；White t） |", "|---|---|",
           f"| 前半 2015–2020 | {pc(b1)}（{t1:+.2f}） |", f"| 後半 2021–2026 | {pc(b2)}（{t2:+.2f}） |", f"| 2021–2023 | {pc(bm)}（{tm:+.2f}） |", f"| 2024–2026 | {pc(bl)}（{tl:+.2f}） |", f"| 全期 | {pc(ba)}（{ta:+.2f}） |",
           "", f"- 盈富翌日開市→收市對 S（只報，2018-11 起）：{pc(be)}（t {te:+.2f}）", f"- 策略（後半；最高／最低兩成先做，方向＝{'順南向' if sg > 0 else '同南向相反'}）：{len(tr)} 日有倉，每次淨 {pc(tr.mean())}（t {ts(tr):+.2f}），年化 Sharpe {sh:.2f}；最近 3 年淨合計 {pc(l3.sum())}、最近 12 個月 {pc(l12.sum())}",
           "- 按年淨合計：" + "、".join(f"{k} {pc(v)}" for k, v in p2.groupby(p2.index.year).sum().items()), f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
