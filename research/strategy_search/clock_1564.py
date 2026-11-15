"""[IDEAS #1564–#1566] 假設 H15：全日時段規律（每個鐘嘅升跌傾向）樣本外仲喺唔喺度、扣成本賺唔賺。Dukascopy H1，2005–2026。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/clock_1564.py [資產…] → CLOCK_1564.md"""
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

OUT = os.path.join(HERE, "CLOCK_1564.md")
A = {"黃金": ("xau/sig/duka_h1/", "貴金屬", 0.00015), "白銀": ("xau/sig/duka_h1_xagusd/", "貴金屬", 0.00015), "EURUSD": ("xau/sig/duka_h1_eurusd/", "外匯", 0.00008), "USDJPY": ("xau/sig/duka_h1_usdjpy/", "外匯", 0.00008),
     "GBPUSD": ("xau/sig/duka_h1_gbpusd/", "外匯", 0.00008), "AUDUSD": ("xau/sig/duka_h1_audusd/", "外匯", 0.00008), "USA500": ("xau/sig/duka_h1_usa500idxusd/", "股指", 0.00010)}
USD_SIDE = {"黃金": 1, "白銀": 1, "EURUSD": 1, "GBPUSD": 1, "AUDUSD": 1, "USDJPY": -1}     # +1＝美元跌時升


def load(name):
    fn = f"/tmp/clock_{name}.pkl"
    if os.path.exists(fn):
        return pickle.load(open(fn, "rb"))
    import gb_rulesim as gb
    g = gb.Gcs(); names = sorted(g.list(A[name][0]))
    with ThreadPoolExecutor(8) as ex:
        parts = list(ex.map(lambda nm: g.read_json(nm) or [], names))
    rows = [(int(r[0]), math.log(r[4] / r[1])) for p in parts for r in p if r[2] != r[3] and r[1] > 0 and r[4] > 0]
    s = pd.Series({t: v for t, v in rows}).sort_index(); s.index = pd.to_datetime(s.index, unit="s", utc=True); s = s[s.abs() < 0.1]; pickle.dump(s, open(fn, "wb")); return s


def sh(x):
    return float(x.mean() / x.std() * np.sqrt(252)) if len(x) > 50 and x.std() > 0 else float("nan")


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 50 and x.std() > 0 else float("nan")


def best_block(m, sign):
    """m＝24 個鐘嘅平均回報；揀連續 1–4 個鐘、累計（× sign）最大。回傳鐘數 list。"""
    best, arg = -1e9, []
    for h0 in range(24):
        for k in range(1, 5):
            hs = [(h0 + j) % 24 for j in range(k)]; v = sign * sum(m[h] for h in hs)
            if v > best:
                best, arg = v, hs
    return arg


def main():
    names = sys.argv[1:] or list(A); R = {}; DIR = {}; G = {}; N = {}; picks = {}
    for n in names:
        s = load(n)
        if len(s) < 20000:
            print("數據唔夠，唔加：", n, len(s)); continue
        loc = s.index.tz_convert("Europe/London"); df = pd.DataFrame({"r": s.values, "h": loc.hour, "y": loc.year, "d": loc.normalize().tz_localize(None)}); gross, net, dirs = [], [], {}
        for y in range(df.y.min() + 5, 2027):
            tr = df[(df.y >= y - 5) & (df.y < y)]; te = df[df.y == y]
            if tr.y.nunique() < 5 or not len(te):
                continue
            m = tr.groupby("h").r.mean().reindex(range(24)).fillna(0.0); sg = np.sign(m); dirs[y] = sg; gross.append((te.r * te.h.map(sg)).groupby(te.d).sum())
            lb, sb = best_block(m, 1), best_block(m, -1); c = A[n][2]; x = te.r * (te.h.isin(lb).astype(float) - te.h.isin(sb).astype(float)); nd = x.groupby(te.d).sum() - 2 * c; net.append(pd.DataFrame({"g": x.groupby(te.d).sum(), "n": nd})); picks.setdefault(n, {})[y] = (lb, sb)
        R[n] = pd.concat(gross); N[n] = pd.concat(net); DIR[n] = dirs; G[n] = df
    cols = list(R); Rm = pd.DataFrame(R); Rm = Rm[(Rm.index >= "2010-01-01") & (Rm.index <= "2026-10-31")]; P = Rm.mean(axis=1).dropna(); h = len(P) // 2; P5 = P[P.index >= "2021-11-01"]; bp = lambda x: f"{1e4 * x:+.2f} 點子"  # noqa: E731
    ok = P.mean() > 0 and ts(P) >= 3 and P.iloc[:h].mean() > 0 and P.iloc[h:].mean() > 0 and P5.mean() >= P.mean() / 2; v = "✅ 支持" if ok else ("❌ 證偽" if P.mean() <= 0 else "未能判斷")
    out = ["# #1564–#1566：假設 H15 全日時段規律（樣本外）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；資產：{'、'.join(cols)}；每年用過去 5 年估每個鐘（倫敦時間）嘅方向，之後一年照做；1 點子＝0.01%；只讀研究", "",
           "## #1564 主測試（未扣成本，所有資產等權）", "", f"- {P.index[0]:%Y-%m}–{P.index[-1]:%Y-%m}，{len(P)} 日：每日平均 {bp(P.mean())}（t {ts(P):+.2f}），年化 Sharpe {sh(P):.2f}", f"- 前半 {bp(P.iloc[:h].mean())}（t {ts(P.iloc[:h]):+.2f}）、後半 {bp(P.iloc[h:].mean())}（t {ts(P.iloc[h:]):+.2f}）；最近 5 年 {bp(P5.mean())}（t {ts(P5):+.2f}）",
           f"- 判決：**{v}**", "", "## #1565 一般有效性", "", "| 資產 | 樣本外每日平均（t） | Sharpe | 最近 5 年（t） |", "|---|---|---|---|"]
    na = 0
    for n in cols:
        x = Rm[n].dropna(); x5 = x[x.index >= "2021-11-01"]; na += x.mean() > 0 and ts(x) >= 2; out.append(f"| {n} | {bp(x.mean())}（t {ts(x):+.2f}） | {sh(x):.2f} | {bp(x5.mean())}（t {ts(x5):+.2f}） |")
    grp = {c: Rm[[n for n in cols if A[n][1] == c]].mean(axis=1).dropna() for c in ("貴金屬", "外匯") if any(A[n][1] == c for n in cols)}; okb = all(g.mean() > 0 and ts(g) >= 2 for g in grp.values()) and len(grp) == 2
    # (c) 跨類別：用黃金嘅方向做外匯（按美元腳方向調整），用 EURUSD 嘅方向做黃金
    def cross(src, dst):
        df = G[dst]; parts = []
        for y, sg in DIR[src].items():
            te = df[df.y == y]
            if len(te):
                parts.append((te.r * te.h.map(sg) * USD_SIDE[src] * USD_SIDE[dst]).groupby(te.d).sum())
        x = pd.concat(parts); return x[(x.index >= "2010-01-01") & (x.index <= "2026-10-31")]
    cr = []
    for src, dst in (("黃金", "EURUSD"), ("黃金", "USDJPY"), ("EURUSD", "黃金"), ("EURUSD", "白銀")):
        if src in G and dst in G:
            x = cross(src, dst); cr.append(x.mean() > 0); out.append(f"| 跨類別：{src} 嘅方向做 {dst} | {bp(x.mean())}（t {ts(x):+.2f}） | {sh(x):.2f} | — |")
    okc = bool(cr) and all(cr); ok65 = na >= 0.7 * len(cols) and okb and okc
    out += ["", "- (a) 個別顯著 " + f"{na}／{len(cols)} → {'✓' if na >= 0.7 * len(cols) else '✗'}；(b) " + "、".join(f"{c} {bp(g.mean())}（t {ts(g):+.2f}）" for c, g in grp.items()) + f" → {'✓' if okb else '✗'}；(c) 跨類別 {'✓' if okc else '✗'} → **{'✅ 過' if ok65 else '❌ 未過'}**", ""]
    Ng = pd.DataFrame({n: N[n].g for n in cols}); Nn = pd.DataFrame({n: N[n].n for n in cols}); f = lambda X: X[(X.index >= "2010-01-01") & (X.index <= "2026-10-31")].mean(axis=1).dropna()  # noqa: E731
    g, q = f(Ng), f(Nn); h2 = len(q) // 2; q5 = q[q.index >= "2021-11-01"]; ok66 = sh(q) >= 1.0 and sh(q.iloc[:h2]) > 0.5 and sh(q.iloc[h2:]) > 0.5 and sh(q5) > 0.5
    out += ["## #1566 扣成本賺唔賺錢（每個資產一個做多時段＋一個做空時段）", "", "| | 每日平均 | Sharpe | 前半／後半 | 最近 5 年 |", "|---|---|---|---|---|",
            f"| 未扣成本 | {bp(g.mean())}（t {ts(g):+.2f}） | {sh(g):.2f} | {sh(g.iloc[:h2]):.2f}／{sh(g.iloc[h2:]):.2f} | {sh(g[g.index >= '2021-11-01']):.2f} |", f"| 扣成本 | {bp(q.mean())}（t {ts(q):+.2f}） | {sh(q):.2f} | {sh(q.iloc[:h2]):.2f}／{sh(q.iloc[h2:]):.2f} | {sh(q5):.2f} |", "",
            f"- 判決：**{'✅ 合格' if ok66 else '❌ 唔合格'}**", "", "| 資產 | 未扣成本每日 | 扣成本每日 | 扣成本 Sharpe | 2026 年揀中：做多時段／做空時段（倫敦時間） |", "|---|---|---|---|---|"]
    for n in cols:
        a, b = Ng[n].dropna(), Nn[n].dropna(); a = a[a.index >= "2010-01-01"]; b = b[b.index >= "2010-01-01"]; ly = max(picks[n]); lb, sb = picks[n][ly]; out.append(f"| {n} | {bp(a.mean())} | {bp(b.mean())} | {sh(b):.2f} | {lb[0]:02d}–{(lb[-1] + 1) % 24:02d}／{sb[0]:02d}–{(sb[-1] + 1) % 24:02d} |")
    out.append("")
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
