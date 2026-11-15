"""[IDEAS #1531–#1533] 假設 H7：天覆規則只做多，對買入持有有冇 alpha。用 #1527 嘅成交快取（冇就先跑 general_1527.py）。
用法：python3 research/strategy_search/longonly_1531.py → research/strategy_search/LONGONLY_1531.md"""
import datetime as dt
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import general_1527 as G   # noqa: E402
import persist_1523 as PS  # noqa: E402

OUT = os.path.join(HERE, "LONGONLY_1531.md")
IDX = pd.period_range("2006-01", "2026-10", freq="M")


def bh(tk):
    days = G.ohlc(tk); s = pd.Series([r["c"] for _, r in days], index=pd.to_datetime([k * 86400 for k, _ in days], unit="s"))
    m = s.groupby(s.index.to_period("M")).last().pct_change().reindex(IDX)
    return m / m.std()


def ols(y, x):
    d = pd.concat([y, x], axis=1).dropna(); Y = d.iloc[:, 0].values; X = np.column_stack([np.ones(len(d)), d.iloc[:, 1].values])
    b = np.linalg.lstsq(X, Y, rcond=None)[0]; e = Y - X @ b; se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * (e @ e) / (len(Y) - 2))
    return float(b[0]), float(b[0] / se[0]), float(b[1])


def main():
    res = pickle.load(open(G.CACHE, "rb")); cls = {n: c for c, n, _, _ in G.MK}; tks = {n: t for _, n, t, _ in G.MK}; ng = [n for n in res if n != "黃金" and isinstance(res[n], list)]
    M = pd.DataFrame({n: G.monthly([q for q in res[n] if q[3] == 1], IDX) for n in ng}); B = pd.DataFrame({n: bh(tks[n]) for n in ng})
    M = M.where(B.notna())   # 未有數據嘅月份唔計
    def pool(cols):
        return M[cols].mean(axis=1), B[cols].mean(axis=1)
    def line(lab, cols):
        p, b = pool(cols); a, t, be = ols(p, b); h = len(IDX) // 2; a1, t1, _ = ols(p.iloc[:h], b.iloc[:h]); a2, t2, _ = ols(p.iloc[h:], b.iloc[h:]); r = p[p.index.year >= 2021]
        return f"| {lab} | {len(cols)} | {p.mean():+.3f}R | {a:+.3f}R（t {t:+.2f}） | {be:.2f} | {a1:+.3f}（t {t1:+.2f}）／{a2:+.3f}（t {t2:+.2f}） | {G.sh(p):.2f} | {G.sh(p.iloc[:h]):.2f}／{G.sh(p.iloc[h:]):.2f} | {G.sh(r):.2f} | {G.sh(b.dropna()):.2f} |", (a, t, a1, a2, G.sh(p), G.sh(p.iloc[:h]), G.sh(p.iloc[h:]), G.sh(r))
    hd = ["| 組合 | 市場數 | 只做多每月 | alpha（t） | beta | 前半／後半 alpha | 只做多 Sharpe | 前半／後半 | 2021–26 | 買入持有 Sharpe |", "|---|---|---|---|---|---|---|---|---|---|"]
    l_all, s_all = line("38 個非黃金市場", ng); nb = [n for n in ng if n != "比特幣"]; l_nb, s_nb = line("剔走比特幣", nb); l_bk, _ = line("券商有嘅", [n for n in ng if n in G.BROKER])
    a, t, a1, a2, s, s1, s2, sr = s_all
    v31 = "✅ 支持" if a > 0 and t >= 2 and a1 > 0 and a2 > 0 else ("❌ 證偽" if a <= 0 else "未能判斷")
    per = {}
    for n in ng:
        al, tt, be = ols(M[n], B[n]); x = M[n].dropna(); days = sum((q[2] - q[1]) / 86400 for q in res[n] if q[3] == 1); per[n] = (al, tt, be, G.sh(x), G.sh(B[n].dropna()), float(x.sum()), int(sum(1 for q in res[n] if q[3] == 1)))
    na = sum(1 for v in per.values() if v[0] > 0); nsh = sum(1 for v in per.values() if v[3] > v[4]); n = len(ng)
    v32 = "✅ 支持" if na >= 25 and nsh >= 25 else ("❌ 證偽" if min(na, nsh) <= 19 else "未能判斷")
    ok33 = s >= 0.5 and s1 > 0.3 and s2 > 0.3 and sr > 0.5 and s_nb[1] >= 2
    L = ["# #1531–#1533：假設 H7 天覆規則只做多對買入持有（38 個非黃金市場，2006–2026）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；用 #1527 嘅成交只留做多；買入持有＝月回報 ÷ 全期標準差（唔扣成本）；alpha＝只做多月 R 對買入持有做迴歸嘅截距；只讀研究", "",
         "## #1531 主測試同 #1533 穩健性", ""] + hd + [l_all, l_nb, l_bk, "", f"- #1531 判決：**{v31}**", f"- #1533 判決：**{'✅ 合格' if ok33 else '❌ 唔合格'}**（Sharpe {s:.2f}、前後半 {s1:.2f}／{s2:.2f}、2021–26 {sr:.2f}；剔走比特幣 alpha t {s_nb[1]:+.2f}）", "",
         "## 分資產類別（描述性）", ""] + hd
    for c in ("貴金屬", "股指", "債", "能源＋商品", "外匯"):
        L.append(line(c, [k for k in ng if PS.CLS5.get(cls[k], cls[k]) == c])[0])
    L += ["", "## #1532 逐個市場", "", f"- alpha 為正 {na}／{n}；只做多 Sharpe 高過買入持有 {nsh}／{n} → **{v32}**", "", "| 市場 | 類別 | 做多張數 | R 合計 | alpha（t） | beta | 只做多 Sharpe | 買入持有 Sharpe |", "|---|---|---|---|---|---|---|---|"]
    for k, v in sorted(per.items(), key=lambda kv: -kv[1][1]):
        L.append(f"| {k} | {cls[k]} | {v[6]} | {v[5]:+.1f} | {v[0]:+.3f}（t {v[1]:+.2f}） | {v[2]:.2f} | {v[3]:.2f} | {v[4]:.2f} |")
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
