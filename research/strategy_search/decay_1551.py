"""[IDEAS #1551–#1553] 假設 H11：已發表嘅跨資產／日曆效應，發表後普遍減弱。七條簡化版效應，按發表年分前後。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/decay_1551.py → DECAY_1551.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import direction_1445 as DR     # noqa: E402
import goldlead_oos_1543 as GO  # noqa: E402
import persist_1523 as PS       # noqa: E402
import premia_1453 as PM        # noqa: E402

OUT = os.path.join(HERE, "DECAY_1551.md")
END = "2026-10-31"
FXQ = {"AUD": ("DEXUSAL", 1, "AU"), "NZD": ("DEXUSNZ", 1, "NZ"), "GBP": ("DEXUSUK", 1, "GB"), "EUR": ("DEXUSEU", 1, "EZ"), "CAD": ("DEXCAUS", -1, "CA"), "CHF": ("DEXSZUS", -1, "CH"), "JPY": ("DEXJPUS", -1, "JP"), "NOK": ("DEXNOUS", -1, "NO"), "SEK": ("DEXSDUS", -1, "SE")}


def trend():
    P, V, cls = {}, {}, {}
    for cat, name, tk in [(c, n, t) for c, n, t, _ in DR.MK] + PS.FX:
        s = PM.series(tk)
        if s is not None:
            P[name] = s.resample("ME").last(); V[name] = (s.pct_change().rolling(60).std() * np.sqrt(252)).resample("ME").last(); cls[name] = cat
    P, V = pd.DataFrame(P), pd.DataFrame(V); P = P[P.index <= END]; V = V.reindex(P.index); R = P.pct_change(fill_method=None); R = R.where(R.abs() < 1.0); own = np.sign(P / P.shift(12) - 1)
    e1, _ = GO.port(own, list(P.columns), V, R, "2001-10-31"); eq = [n for n in P.columns if cls[n] == "股指"]; g = own["美債 10 年期貨"]; e2, _ = GO.port(pd.DataFrame({n: g for n in eq}), eq, V, R, "2001-10-31")
    return e1, e2


def calendar():
    tk = {n: t for _, n, t, _ in DR.MK}; s = PM.series(tk["標普 500"]); s = s[s.index <= END]; r = s.pct_change().dropna(); per = r.index.to_period("M"); e3, e5 = {}, {}
    for m, x in r.groupby(per):
        if len(x) < 15:
            continue
        tom = np.zeros(len(x), bool); tom[:3] = True; tom[-1] = True; e3[m.to_timestamp("M")] = 21 * (x[tom].mean() - x[~tom].mean()); mon = x.index.weekday == 0
        if mon.any():
            e5[m.to_timestamp("M")] = 21 * (x[~mon].mean() - x[mon].mean())
    rm = s.resample("ME").last().pct_change().dropna(); e4 = rm * np.where(rm.index.month.isin([11, 12, 1, 2, 3, 4]), 1.0, -1.0)
    return pd.Series(e3), e4, pd.Series(e5)


def fx():
    def rate(c):
        d = pd.read_csv(os.path.join(GO.MD, f"fred_IR3TIB01{c}M156N.csv"), index_col=0, parse_dates=True).iloc[:, 0]; d = pd.to_numeric(d, errors="coerce").dropna(); d.index = d.index + pd.offsets.MonthEnd(0); return d
    us = rate("US"); X, D = {}, {}
    for c, (sid, sgn, rc) in FXQ.items():
        p = GO.fred(sid); p = p if sgn > 0 else 1 / p; pm = p.resample("ME").last(); df = (rate(rc) - us).reindex(pm.index); X[c] = pm.pct_change(fill_method=None).shift(-1) + df / 1200; D[c] = df    # X[t]＝t→t+1 嘅超額回報
    X, D = pd.DataFrame(X), pd.DataFrame(D); X = X[(X.index >= "1985-12-31") & (X.index < END)]; D = D.reindex(X.index); mom = X.shift(1).rolling(3).sum()   # 到 t 為止已實現嘅過去 3 個月

    def ls(score):
        out = {}
        for d in X.index:
            v = score.loc[d].dropna(); v = v[X.loc[d, v.index].notna()]
            if len(v) >= 6:
                o = v.sort_values(); out[d + pd.offsets.MonthEnd(1)] = X.loc[d, o.index[-3:]].mean() - X.loc[d, o.index[:3]].mean()
        return pd.Series(out)
    return ls(D), ls(mom)


def sh(x):
    return float(x.mean() / x.std() * np.sqrt(12)) if len(x) > 12 and x.std() > 0 else float("nan")


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 12 and x.std() > 0 else float("nan")


def main():
    e1, e2 = trend(); e3, e4, e5 = calendar(); e6, e7 = fx()
    E = [("E1 自己趨勢（39 個市場）", 2012, e1), ("E2 債帶股（12 個股指）", 2020, e2), ("E3 月初月尾（標普）", 1988, e3), ("E4 萬聖節（標普）", 2002, e4), ("E5 星期一（標普）", 1980, e5), ("E6 利差交易（G10）", 2007, e6), ("E7 貨幣動量（G10）", 2012, e7)]
    out = ["# #1551–#1553：假設 H11 已發表效應發表後有冇減弱", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；七條效應都係簡化版；分界＝發表年年底；E3–E7 未扣交易成本；只讀研究", "",
           "| 效應 | 發表年 | 發表前（期間） | 發表前 Sharpe（t） | 發表後 Sharpe（t） | 減弱？ | 最近 10 年 Sharpe | 生存？ | 候選？ |", "|---|---|---|---|---|---|---|---|---|"]
    nd = 0; Z = []; surv = []; cand = []; pts = []
    for lab, yr, s in E:
        s = s.dropna(); s = s[s.index <= END]; pre, post = s[s.index.year <= yr], s[s.index.year > yr]; a, b = sh(pre), sh(post); dec = b < a; nd += dec; l10 = sh(s[s.index >= "2016-11-01"]); sv = b >= 0.3 and ts(post) >= 2; cd = b >= 0.5 and l10 >= 0.5
        surv += [lab] if sv else []; cand += [lab] if cd else []; pts.append((ts(pre), a - b)); z = s / s.std(); Z.append(pd.DataFrame({"z": z - z.mean(), "x": (s.index.year > yr).astype(float) - (s.index.year > yr).mean(), "m": s.index}))
        out.append(f"| {lab} | {yr} | {pre.index[0]:%Y-%m}–{yr}（{len(pre)} 個月） | {a:.2f}（{ts(pre):+.2f}） | {b:.2f}（{ts(post):+.2f}；{len(post)} 個月） | {'✓' if dec else '✗'} | {l10:.2f} | {'✓' if sv else '✗'} | {'✓' if cd else '✗'} |")
    Z = pd.concat(Z); bx = float((Z.x * Z.z).sum() / (Z.x ** 2).sum()); Z["u"] = Z.x * (Z.z - bx * Z.x); se = float(np.sqrt((Z.groupby("m").u.sum() ** 2).sum()) / (Z.x ** 2).sum()); tb = bx / se
    v = "✅ 支持" if nd >= 6 and bx < 0 and tb <= -2 else ("❌ 證偽" if nd <= 3 else "未能判斷")
    rk = pd.DataFrame(pts, columns=["t", "d"]).rank(); rho = float(np.corrcoef(rk.t, rk.d)[0, 1])
    out += ["", "## #1551 主測試", "", f"- 發表後 Sharpe 低過發表前：{nd}／7", f"- 合併迴歸（標準化月回報對「發表後」，效應固定效果，按月份分群）：係數 {bx:+.3f}（t {tb:+.2f}）；即係發表後每月回報平均低咗 {abs(bx):.3f} 個標準差" if bx < 0 else f"- 合併迴歸係數 {bx:+.3f}（t {tb:+.2f}）", f"- 判決：**{v}**", "",
            "## #1552 邊啲仲生存", "", f"- 生存（發表後 Sharpe ≥ 0.3 而且 t ≥ 2）：{'、'.join(surv) or '冇'}", f"- 發表前 t 值同減弱幅度嘅等級相關（只得七個點，描述性）：{rho:+.2f}", "", "### 發表後每 5 年 Sharpe（描述性）", "", "| 效應 | 第 1–5 年 | 第 6–10 年 | 第 11–15 年 | 第 16–20 年 | 之後 |", "|---|---|---|---|---|---|"]
    for lab, yr, s in E:
        s = s.dropna(); c = []
        for k in range(5):
            x = s[(s.index.year > yr + 5 * k) & ((s.index.year <= yr + 5 * k + 5) if k < 4 else True)]; c.append(f"{sh(x):.2f}" if len(x) >= 24 else "—")
        out.append(f"| {lab} | " + " | ".join(c) + " |")
    out += ["", "## #1553 而家仲賺唔賺錢", "", f"- 候選（發表後 Sharpe ≥ 0.5 而且最近 10 年 ≥ 0.5；未扣成本）：{'、'.join(cand) or '冇'}", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
