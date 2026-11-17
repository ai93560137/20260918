"""[IDEAS #11006] 假設 R7：農曆新年前 15 個交易日黃金偏強。規格同門檻以 IDEAS 預先登記為準（11-16 21:25 UTC），只測一次。
用法：python3 research/strategy_search/goldcny_11006.py → GOLDCNY_11006.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402  Yahoo 日線（上證，用嚟推春節）

OUT = os.path.join(HERE, "GOLDCNY_11006.md")
END = os.environ.get("OBS_END", "2026-10-31")   # 預設＝原報告終點（可重現）；前向影子用環境變數 OBS_END 延長
MD = os.path.join(HERE, "..", "macro_data")
COST = 0.00025


def cny_starts():
    sh = PM.series("000001.SS"); d = sh.index; bd = pd.bdate_range(d[0], d[-1]); closed = bd.difference(d)
    s = pd.Series(closed, index=closed); blk = (s.diff().dt.days > 3).cumsum(); out = []
    for _, g in s.groupby(blk.values):
        st = g.iloc[0]
        if len(g) >= 3 and ((st.month == 1 and st.day >= 15) or (st.month == 2 and st.day <= 25)):
            out.append(st)
    return pd.DatetimeIndex(out)


def ts(x):
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else float("nan")


def excess(px, starts, n):
    rows = []
    for st in starts:
        k = px.index.searchsorted(st) - 1          # 休市段開始前最後一個交易日
        if k - n - 250 < 0:
            continue
        r = px.iloc[k] / px.iloc[k - n] - 1
        drift = px.iloc[k - n - 250:k - n].pct_change().mean() * n
        rows.append((st, r, r - drift))
    return pd.DataFrame(rows, columns=["st", "r", "ex"]).set_index("st")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    starts = cny_starts()
    G = pd.read_csv(os.path.join(MD, "stooq_xauusd_d.csv"), parse_dates=["Date"]).set_index("Date").Close
    S = pd.read_csv(os.path.join(MD, "stooq_xagusd_d.csv"), parse_dates=["Date"]).set_index("Date").Close
    G, S = G[G.index <= END], S[S.index <= END]
    E = excess(G, starts, 15); ES = excess(S, starts, 15)
    a, b = E.ex[E.index < "2012-01-01"], E.ex[E.index >= "2012-01-01"]
    net = E.r - COST; l3 = net[net.index >= "2024-01-01"]; l26 = net[net.index.year == 2026]
    c1 = E.ex.mean() > 0 and ts(E.ex) >= 2.5
    c2 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean()
    c3 = ES.ex.mean() > 0 and ts(ES.ex) >= 1.5
    c4 = l3.sum() > 0 and len(l26) == 1 and l26.iloc[0] > 0
    ok = c1 and c2 and c3 and c4
    out = ["# #11006：假設 R7 農曆新年前 15 個交易日黃金偏強", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；XAUUSD／XAGUSD 日線（Stooq）；春節由上證休市推算 {len(starts)} 次（{starts[0]:%Y}–{starts[-1]:%Y}）；超額＝窗內回報 − 之前 250 日平均漂移 × 15；只讀研究，只測一次", "",
           "| 組 | 次數 | 超額平均 | t | 為正 | 原始回報平均 |", "|---|---|---|---|---|---|",
           f"| 黃金全期 | {len(E)} | {pc(E.ex.mean())} | {ts(E.ex):+.2f} | {100 * (E.ex > 0).mean():.0f}% | {pc(E.r.mean())} |",
           f"| 黃金前半 1998–2011 | {len(a)} | {pc(a.mean())} | {ts(a):+.2f} | {100 * (a > 0).mean():.0f}% | |",
           f"| 黃金後半 2012–2026 | {len(b)} | {pc(b.mean())} | {ts(b):+.2f} | {100 * (b > 0).mean():.0f}% | |",
           f"| 白銀（跨市場） | {len(ES)} | {pc(ES.ex.mean())} | {ts(ES.ex):+.2f} | {100 * (ES.ex > 0).mean():.0f}% | {pc(ES.r.mean())} |", "",
           f"- (1) 超額 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半都正、後 ≥ 前 0.8：{'✓' if c2 else '✗'}；(3) 白銀 t ≥ 1.5：{'✓' if c3 else '✗'}；(4) 2024–2026 扣成本合計 {pc(l3.sum())}、2026 {pc(l26.iloc[0]) if len(l26) else '—'}：{'✓' if c4 else '✗'}",
           "- 逐次（春節休市開始日：超額）：" + "、".join(f"{x:%Y-%m-%d} {pc(v)}" for x, v in E.ex.items()), "",
           "## 只報：其他窗長（黃金超額）", ""]
    for n in (10, 20):
        X = excess(G, starts, n).ex; out.append(f"- {n} 日：{pc(X.mean())}（t {ts(X):+.2f}，{len(X)} 次）")
    out += ["", f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
