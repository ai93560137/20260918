"""[IDEAS #1571–#1573] 假設 H18：倫敦 11:00–13:00（歐洲央行定盤前）美元普遍升值。驗證用未睇過嘅 USDCHF、USDCAD、NZDUSD；對照 EURGBP、EURJPY。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/fixusd_1571.py → FIXUSD_1571.md"""
import datetime as dt
import math
import os
import pickle
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "gb_rulesim"))

OUT = os.path.join(HERE, "FIXUSD_1571.md")
NEW = {"USDCHF": (1, 0.00010), "USDCAD": (1, 0.00010), "NZDUSD": (-1, 0.00010)}          # (做多美元方向, 每個來回成本)
SEEN = {"EURUSD": (-1, 0.00008), "USDJPY": (1, 0.00008), "GBPUSD": (-1, 0.00008), "AUDUSD": (-1, 0.00008)}
CROSS = ("EURGBP", "EURJPY")


def load(sym):
    fn = f"/tmp/h1_{sym}.pkl"
    if os.path.exists(fn):
        return pickle.load(open(fn, "rb"))
    import gb_rulesim as gb
    g = gb.Gcs(); names = sorted(g.list(f"xau/sig/duka_h1_{sym.lower().replace('_all', '')}/"))     # 「EURUSD_ALL」＝連 2003–2004 一齊讀（另一個快取檔）
    with ThreadPoolExecutor(8) as ex:
        parts = list(ex.map(lambda nm: g.read_json(nm) or [], names))
    rows = {int(r[0]): math.log(r[4] / r[1]) for p in parts for r in p if r[2] != r[3] and r[1] > 0 and r[4] > 0}
    s = pd.Series(rows).sort_index(); s.index = pd.to_datetime(s.index, unit="s", utc=True); s = s[s.abs() < 0.1]; print(sym, len(names), "個月", len(s), "根", flush=True); pickle.dump((s, len(names)), open(fn, "wb")); return s, len(names)


def window(sym, hours):
    s, n = load(sym); loc = s.index.tz_convert("Europe/London"); df = pd.DataFrame({"r": s.values, "h": loc.hour, "d": loc.normalize().tz_localize(None)}); x = df[df.h.isin(hours)]; g = x.groupby("d"); w = g.r.sum()[g.r.count() == len(hours)]
    return w[(w.index <= "2026-10-31") & (w.index.dayofweek < 5)]


def window_utc(sym, hours):
    s, n = load(sym); df = pd.DataFrame({"r": s.values, "h": s.index.hour, "d": s.index.normalize().tz_localize(None)}); x = df[df.h.isin(hours)]; g = x.groupby("d"); w = g.r.sum()[g.r.count() == len(hours)]
    return w[(w.index <= "2026-10-31") & (w.index.dayofweek < 5)]


def sh(x):
    x = x.dropna(); return float(x.mean() / x.std() * np.sqrt(252)) if len(x) > 50 and x.std() > 0 else float("nan")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 50 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f} 點子"  # noqa: E731
    W = pd.DataFrame({s: sg * window(s, (11, 12)) for s, (sg, _) in NEW.items()}); P = W.mean(axis=1).dropna(); h = len(P) // 2; P5 = P[P.index >= "2021-11-01"]
    ok = P.mean() > 0 and ts(P) >= 3 and P.iloc[:h].mean() > 0 and P.iloc[h:].mean() > 0 and P5.mean() >= P.mean() / 2 and all(W[c].mean() > 0 for c in W); v = "✅ 支持" if ok else ("❌ 證偽" if P.mean() <= 0 else "未能判斷")
    out = ["# #1571–#1573：假設 H18 定盤前美元升（倫敦 11:00–13:00）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；回報一律按「做多美元」方向；1 點子＝0.01%；只讀研究", "",
           "## #1571 驗證（未睇過嘅三個貨幣對）", "", "| 貨幣對 | 每日視窗回報（t） | 前半 | 後半 | 最近 5 年（t） |", "|---|---|---|---|---|"]
    for c in W:
        x = W[c].dropna(); k = len(x) // 2; x5 = x[x.index >= "2021-11-01"]; out.append(f"| {c}（做多美元） | {bp(x.mean())}（t {ts(x):+.2f}） | {bp(x.iloc[:k].mean())} | {bp(x.iloc[k:].mean())} | {bp(x5.mean())}（t {ts(x5):+.2f}） |")
    out += [f"| 三個等權，{len(P)} 日（{P.index[0]:%Y-%m}–{P.index[-1]:%Y-%m}） | {bp(P.mean())}（t {ts(P):+.2f}） | {bp(P.iloc[:h].mean())}（t {ts(P.iloc[:h]):+.2f}） | {bp(P.iloc[h:].mean())}（t {ts(P.iloc[h:]):+.2f}） | {bp(P5.mean())}（t {ts(P5):+.2f}） |", "", f"- 判決：**{v}**", "",
            "## #1572 美元效應定歐元效應", "", "| 交叉盤 | 同一視窗回報（t） | 最近 5 年（t） |", "|---|---|---|"]
    tc = []
    for c in CROSS:
        x = window(c, (11, 12)); tc.append(ts(x)); out.append(f"| {c} | {bp(x.mean())}（t {ts(x):+.2f}） | {bp(x[x.index >= '2021-11-01'].mean())}（t {ts(x[x.index >= '2021-11-01']):+.2f}） |")
    kind = "美元效應（交叉盤冇反應）" if all(abs(t) < 2 for t in tc) else ("歐元效應（交叉盤歐元都跌）" if all(t <= -2 for t in tc) else "混合")
    A = pd.DataFrame({s: sg * window(s, (13, 14)) for s, (sg, _) in NEW.items()}).mean(axis=1).dropna(); out += ["", f"- 判斷：**{kind}**", f"- 定盤之後兩個鐘（13–15 點），三個驗證貨幣對做多美元：{bp(A.mean())}（t {ts(A):+.2f}）{'——有反彈（美元回落）' if A.mean() < 0 else ''}",
            "- 星期幾（三個等權）：" + "、".join(f"{'一二三四五'[d]} {bp(P[P.index.dayofweek == d].mean())}" for d in range(5)), "- 月尾最後 3 個交易日 對 其他日子：" + (lambda e: f"{bp(P[e].mean())} 對 {bp(P[~e].mean())}")(pd.Series(P.index, index=P.index).groupby(P.index.to_period('M')).rank(ascending=False) <= 3),
            "- 逐年（三個等權，未扣成本）：" + "、".join(f"{y} {1e4 * x.mean():+.1f}" for y, x in P.groupby(P.index.year)), ""]
    N = pd.DataFrame({s: W[s] - c for s, (_, c) in NEW.items()}); Q = N.mean(axis=1).dropna(); k = len(Q) // 2; Q5 = Q[Q.index >= "2021-11-01"]; yr = {y: x.mean() for y, x in Q.groupby(Q.index.year) if 2021 <= y <= 2025}; ny = sum(v > 0 for v in yr.values())
    ok73 = sh(Q) >= 1.0 and sh(Q.iloc[:k]) > 0.5 and sh(Q.iloc[k:]) > 0.5 and sh(Q5) > 0.5 and ny >= 4
    out += ["## #1573 扣成本賺唔賺錢", "", "| 組合 | 每日平均 | Sharpe | 前半／後半 | 最近 5 年 |", "|---|---|---|---|---|", f"| 三個驗證貨幣對，未扣成本 | {bp(P.mean())} | {sh(P):.2f} | {sh(P.iloc[:h]):.2f}／{sh(P.iloc[h:]):.2f} | {sh(P5):.2f} |",
            f"| 三個驗證貨幣對，扣成本 | {bp(Q.mean())}（t {ts(Q):+.2f}） | {sh(Q):.2f} | {sh(Q.iloc[:k]):.2f}／{sh(Q.iloc[k:]):.2f} | {sh(Q5):.2f} |"]
    ALL = {**NEW, **SEEN}; W7 = pd.DataFrame({s: sg * window(s, (11, 12)) for s, (sg, _) in ALL.items()}); N7 = pd.DataFrame({s: W7[s] - c for s, (_, c) in ALL.items()}); N7b = pd.DataFrame({s: W7[s] - 2 * c for s, (_, c) in ALL.items()})
    for lab, X in (("七個美元貨幣對，未扣成本（描述性）", W7), ("七個美元貨幣對，扣成本（描述性）", N7), ("七個美元貨幣對，成本加倍（描述性）", N7b)):
        q = X.mean(axis=1).dropna(); kk = len(q) // 2; out.append(f"| {lab} | {bp(q.mean())}（t {ts(q):+.2f}） | {sh(q):.2f} | {sh(q.iloc[:kk]):.2f}／{sh(q.iloc[kk:]):.2f} | {sh(q[q.index >= '2021-11-01']):.2f} |")
    out += ["", f"- 2021–2025 逐年扣成本（三個驗證貨幣對）：" + "、".join(f"{y} {1e4 * v:+.2f}" for y, v in yr.items()) + f" → {ny}／5 年為正", f"- 判決：**{'✅ 合格' if ok73 else '❌ 唔合格'}**", "", "| 貨幣對 | 未扣成本每日 | 扣成本每日 | 扣成本 Sharpe | 最近 5 年扣成本 Sharpe |", "|---|---|---|---|---|"]
    for s, (_, c) in ALL.items():
        x = W7[s].dropna(); out.append(f"| {s}{'' if s in NEW else '（已睇過）'} | {bp(x.mean())} | {bp(x.mean() - c)} | {sh(x - c):.2f} | {sh((x - c)[x.index >= '2021-11-01']):.2f} |")
    out.append("")
    # ---- #1574／#1575：東京定盤後（UTC 01–04）做空美元
    T = pd.DataFrame({s: -sg * window_utc(s, (1, 2, 3)) for s, (sg, _) in NEW.items()}); PT = T.mean(axis=1).dropna(); h = len(PT) // 2; PT5 = PT[PT.index >= "2021-11-01"]
    okT = PT.mean() > 0 and ts(PT) >= 3 and PT.iloc[:h].mean() > 0 and PT.iloc[h:].mean() > 0 and PT5.mean() >= PT.mean() / 2 and all(T[c].mean() > 0 for c in T); vT = "✅ 支持" if okT else ("❌ 證偽" if PT.mean() <= 0 else "未能判斷")
    out += ["## #1574 東京定盤後美元跌（UTC 01:00–04:00，做空美元；三個未睇過嘅貨幣對）", "", "| 貨幣對 | 每日視窗回報（t） | 前半 | 後半 | 最近 5 年（t） |", "|---|---|---|---|---|"]
    for c in T:
        x = T[c].dropna(); k = len(x) // 2; x5 = x[x.index >= "2021-11-01"]; out.append(f"| {c}（做空美元） | {bp(x.mean())}（t {ts(x):+.2f}） | {bp(x.iloc[:k].mean())} | {bp(x.iloc[k:].mean())} | {bp(x5.mean())}（t {ts(x5):+.2f}） |")
    out += [f"| 三個等權，{len(PT)} 日 | {bp(PT.mean())}（t {ts(PT):+.2f}） | {bp(PT.iloc[:h].mean())}（t {ts(PT.iloc[:h]):+.2f}） | {bp(PT.iloc[h:].mean())}（t {ts(PT.iloc[h:]):+.2f}） | {bp(PT5.mean())}（t {ts(PT5):+.2f}） |", "", f"- 判決：**{vT}**", "",
            "## #1575 兩個視窗合併，扣成本", "", "| 組合 | 每日平均 | Sharpe | 前半／後半 | 最近 5 年 |", "|---|---|---|---|---|"]
    def both(group, mult):
        X = pd.DataFrame({s: (sg * window(s, (11, 12)) - mult * c).add(-sg * window_utc(s, (1, 2, 3)) - mult * c, fill_value=np.nan) for s, (sg, c) in group.items()}); return X.mean(axis=1).dropna()
    for lab, grp, m in (("三個驗證貨幣對，未扣成本", NEW, 0), ("三個驗證貨幣對，扣成本", NEW, 1), ("七個美元貨幣對，扣成本（描述性）", ALL, 1), ("七個美元貨幣對，成本加倍（描述性）", ALL, 2)):
        q = both(grp, m); kk = len(q) // 2; out.append(f"| {lab} | {bp(q.mean())}（t {ts(q):+.2f}） | {sh(q):.2f} | {sh(q.iloc[:kk]):.2f}／{sh(q.iloc[kk:]):.2f} | {sh(q[q.index >= '2021-11-01']):.2f} |")
    q = both(NEW, 1); kk = len(q) // 2; yr = {y: x.mean() for y, x in q.groupby(q.index.year) if 2021 <= y <= 2025}; ny = sum(v > 0 for v in yr.values()); ok75 = sh(q) >= 1.0 and sh(q.iloc[:kk]) > 0.5 and sh(q.iloc[kk:]) > 0.5 and sh(q[q.index >= "2021-11-01"]) > 0.5 and ny >= 4
    out += ["", "- 2021–2025 逐年扣成本（三個驗證貨幣對）：" + "、".join(f"{y} {1e4 * v:+.2f}" for y, v in yr.items()) + f" → {ny}／5 年為正", f"- 判決：**{'✅ 合格' if ok75 else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
