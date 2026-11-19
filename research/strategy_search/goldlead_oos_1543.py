"""[IDEAS #1543–#1545] 黃金帶頭：1986–2005 獨立樣本再驗證（#1543／#1544）＋ 2006–2026 週線版本（#1545）。規則同 #1540 一字不改。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/goldlead_oos_1543.py → GOLDLEAD_OOS_1543.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import direction_1445 as DR  # noqa: E402
import multi_1422 as MU      # noqa: E402
import persist_1523 as PS    # noqa: E402
import premia_1453 as PM     # noqa: E402

OUT = os.path.join(HERE, "GOLDLEAD_OOS_1543.md")
MD = os.path.join(HERE, "..", "macro_data")
REL = {"白銀": 1, "鉑": 1, "鈀": 1, "銅": 1, "AUDUSD": 1, "NZDUSD": 1, "USDCAD": -1}
USD = {"EURUSD": 1, "GBPUSD": 1, "USDCHF": -1, "USDJPY": -1}
CORE = ["白銀", "AUDUSD", "NZDUSD", "USDCAD"]
FRED = {"AUDUSD": "DEXUSAL", "NZDUSD": "DEXUSNZ", "USDCAD": "DEXCAUS", "GBPUSD": "DEXUSUK", "USDCHF": "DEXSZUS", "USDJPY": "DEXJPUS", "EURUSD": "DEXUSEU"}
TV, COST = PS.TV, PS.COST


def fred(sid):
    d = pd.read_csv(os.path.join(MD, f"fred_{sid}.csv"), index_col=0, parse_dates=True).iloc[:, 0]; return pd.to_numeric(d, errors="coerce").dropna()


def stq(name):
    d = MU.stooq(name, "1970-01-01"); s = pd.Series(np.asarray(d["c"], float), index=pd.to_datetime(np.asarray(d["t"], "int64"), unit="s")); return s[~s.index.duplicated()]


def daily_old():
    tk = {n: t for _, n, t, _ in DR.MK}; D = {"黃金": stq("xauusd"), "白銀": stq("xagusd")}
    for n, sid in FRED.items():
        D[n] = fred(sid)
    for n in ("鉑", "鈀", "銅"):
        s = PM.series(tk[n])
        if s is not None:
            D[n] = s
    return D


def daily_new():
    D = {}
    for cat, name, tk in [(c, n, t) for c, n, t, _ in DR.MK] + PS.FX:
        if name == "黃金" or name in REL or name in USD:
            s = PM.series(tk)
            if s is not None:
                D[name] = s
    return D


def panel(D, freq, start, end):
    P = pd.DataFrame({n: s.resample(freq).last() for n, s in D.items()}); V = pd.DataFrame({n: (s.pct_change().rolling(60).std() * np.sqrt(252)).resample(freq).last() for n, s in D.items()}).reindex(P.index)
    P = P[P.index <= end]; V = V.reindex(P.index); R = P.pct_change(fill_method=None); R = R.where(R.abs() < 1.0); return P, V, R


def port(sig, cols, V, R, start):
    cols = [c for c in cols if c in R.columns]; W = (sig[cols] * (TV / V[cols])).clip(-5, 5); Wl = W.shift(1); S = Wl * R[cols] - (Wl - Wl.shift(1)).abs() * COST; S = S[S.index >= start]
    return S.mean(axis=1).dropna(), S


def ols(y, x, lags=0):
    d = pd.concat([y, x], axis=1).dropna(); Y = d.iloc[:, 0].values; X = np.column_stack([np.ones(len(d)), d.iloc[:, 1].values]); XtXi = np.linalg.inv(X.T @ X); b = XtXi @ X.T @ Y; e = Y - X @ b; n = len(Y)
    if lags:
        u = X * e[:, None]; Sg = u.T @ u
        for l in range(1, lags + 1):
            G = u[l:].T @ u[:-l]; Sg += (1 - l / (lags + 1)) * (G + G.T)
        se = np.sqrt(np.diag(XtXi @ Sg @ XtXi))
    else:
        se = np.sqrt(np.diag(XtXi) * (e @ e) / (n - 2))
    return float(b[0]), float(b[0] / se[0]), float(b[1])


def block(title, D, freq, k, kma, start, end, ann, lags, recent=None):
    P, V, R = panel(D, freq, start, end); own = np.sign(P / P.shift(k) - 1); g = own["黃金"]; gma = np.sign(P["黃金"] / P["黃金"].rolling(kma).mean() - 1)
    lead = lambda gg, grp: pd.DataFrame({n: gg * d for n, d in grp.items() if n in P.columns})  # noqa: E731
    sh = lambda x: float(x.mean() / x.std() * np.sqrt(ann)) if len(x) > 12 and x.std() > 0 else float("nan")  # noqa: E731
    ts = lambda x: float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))  # noqa: E731
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    Lr, Lm = port(lead(g, REL), REL, V, R, start); Or, Om = port(own, REL, V, R, start); h = len(Lr) // 2; a, t, b = ols(Lr, Or, lags); a1, t1, _ = ols(Lr.iloc[:h], Or.iloc[:h], lags); a2, t2, _ = ols(Lr.iloc[h:], Or.iloc[h:], lags)
    v = "✅ 支持" if a > 0 and t >= 2 and a1 > 0 and a2 > 0 else ("❌ 證偽" if a <= 0 else "未能判斷")
    unit = "每月" if freq == "ME" else "每週"; avail = "、".join(f"{n}（{Lm[n].dropna().index[0]:%Y-%m} 起）" for n in Lm.columns if Lm[n].notna().any())
    L = [f"## {title}", "", f"- {Lr.index[0]:%Y-%m}–{Lr.index[-1]:%Y-%m}，{len(Lr)} 期；市場：{avail}", "", f"| 組合 | {unit}平均（t） | Sharpe | 前半／後半" + (" | 2021–26" if recent else "") + " |", "|---|---|---|---|" + ("---|" if recent else "")]
    for lab, x in (("黃金帶頭", Lr), ("自己訊號（標準趨勢）", Or), ("各半合併", (Lr + Or) / 2)):
        L.append(f"| {lab} | {pc(x.mean())}（t {ts(x):+.2f}） | {sh(x):.2f} | {sh(x.iloc[:h]):.2f}／{sh(x.iloc[h:]):.2f}" + (f" | {sh(x[x.index.year >= recent]):.2f}" if recent else "") + " |")
    L += ["", f"- 張成迴歸：alpha {pc(a)}（t {t:+.2f}），beta {b:.2f}；前半 {pc(a1)}（t {t1:+.2f}）、後半 {pc(a2)}（t {t2:+.2f}）" + ("；Newey–West 4 期" if lags else ""), f"- 判決：**{v}**", ""]
    per = {}
    for n in Lm.columns:
        x, y = Lm[n].dropna(), Om[n].dropna()
        if len(x) > 24:
            per[n] = ols(x, y, lags) + (sh(x), sh(y))
    Lu, _ = port(lead(g, USD), USD, V, R, start); Ou, _ = port(own, USD, V, R, start); au, tu, _ = ols(Lu, Ou, lags); L10, _ = port(lead(gma, REL), REL, V, R, start); a10, t10, _ = ols(L10, Or, lags)
    L += ["| 檢查 | 結果 |", "|---|---|"] + [f"| {n} | alpha {pc(p[0])}（t {p[1]:+.2f}）；黃金帶頭 Sharpe {p[3]:.2f} 對 自己 {p[4]:.2f} |" for n, p in per.items()]
    L += [f"| 美元組 | alpha {pc(au)}（t {tu:+.2f}）；Sharpe {sh(Lu):.2f} 對 自己 {sh(Ou):.2f} |", f"| 換訊號（黃金對均線） | alpha {pc(a10)}（t {t10:+.2f}）；Sharpe {sh(L10):.2f} |", ""]
    return L, dict(v=v, a=a, t=t, per=per, au=au, a10=a10, s=(sh(Lr), sh(Lr.iloc[:h]), sh(Lr.iloc[h:]), sh(Lr[Lr.index.year >= recent]) if recent else None), so=sh(Or), Lr=Lr, Or=Or)


def main():
    old, new = daily_old(), daily_new()
    out = ["# #1543–#1545：黃金帶頭——獨立樣本再驗證同週線版本", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；規則同 #1540 一字不改；只讀研究", ""]
    L, r = block("#1543／#1544 獨立樣本：1986–2005（月線）", old, "ME", 12, 10, "1986-01-31", "2005-12-31", 12, 0); out += L
    npos = sum(1 for n in CORE if n in r["per"] and r["per"][n][0] > 0); ok44 = npos >= 3 and r["au"] > 0 and r["a10"] > 0; s = r["s"]; money = s[0] >= 0.5 and s[1] > 0.3 and s[2] > 0.3 and s[0] > r["so"]
    out += [f"- #1543 判決：**{r['v']}**", f"- #1544 一般有效性：全期 4 個市場 alpha 為正 {npos}／4；美元組 {'✓' if r['au'] > 0 else '✗'}；換訊號 {'✓' if r['a10'] > 0 else '✗'} → **{'✅ 過' if ok44 else '❌ 未過'}**",
            f"- #1544 賺錢：Sharpe {s[0]:.2f}、前後半 {s[1]:.2f}／{s[2]:.2f}，自己訊號 {r['so']:.2f} → **{'✅ 合格' if money else '❌ 唔合格'}**", ""]
    # 合併（描述性）
    Lm2, r2 = block("月線 2006–2026（即 #1540，用同一程式重算作核對）", new, "ME", 12, 10, PS.START, PS.END, 12, 0, 2021)
    allL = pd.concat([r["Lr"], r2["Lr"]]); allO = pd.concat([r["Or"], r2["Or"]]); a, t, b = ols(allL, allO)
    out += [f"- 兩段合併 1986–2026（描述性；後段係已睇過嘅樣本）：黃金帶頭每月 {100 * allL.mean():+.3f}%，Sharpe {allL.mean() / allL.std() * np.sqrt(12):.2f}；alpha {100 * a:+.3f}%（t {t:+.2f}）", f"- 核對：同一程式重算 2006–2026 月線 alpha {100 * r2['a']:+.3f}%（t {r2['t']:+.2f}）（#1540 報 +0.255%、t 1.80）", ""]
    L, r3 = block("#1545 週線版本：2006–2026", new, "W-FRI", 52, 43, PS.START, PS.END, 52, 4, 2021); out += L; s = r3["s"]
    out += [f"- #1545 判決：**{r3['v']}**；扣成本 Sharpe {s[0]:.2f}、前後半 {s[1]:.2f}／{s[2]:.2f}、2021–26 {s[3]:.2f} → 賺錢 **{'✅ 合格' if (s[0] >= 0.5 and s[1] > 0.3 and s[2] > 0.3 and s[3] > 0.5) else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
