"""[IDEAS #1540–#1542] 假設 H10：黃金帶頭（黃金 12 個月趨勢方向預測相關市場下個月回報，而且係自己訊號之外嘅額外資訊）。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/goldlead_1540.py → GOLDLEAD_1540.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import direction_1445 as DR  # noqa: E402
import persist_1523 as PS    # noqa: E402
import premia_1453 as PM     # noqa: E402

OUT = os.path.join(HERE, "GOLDLEAD_1540.md")
REL = {"白銀": 1, "鉑": 1, "鈀": 1, "銅": 1, "AUDUSD": 1, "NZDUSD": 1, "USDCAD": -1}
USD = {"EURUSD": 1, "GBPUSD": 1, "USDCHF": -1, "USDJPY": -1}
BROKER = ["白銀", "AUDUSD", "NZDUSD", "USDCAD"]


def data():
    P, V, cls = {}, {}, {}
    for cat, name, tk in [(c, n, t) for c, n, t, _ in DR.MK] + PS.FX:
        s = PM.series(tk)
        if s is None:
            continue
        r = s.pct_change(); P[name] = s.resample("ME").last(); V[name] = (r.rolling(60).std() * np.sqrt(252)).resample("ME").last(); cls[name] = cat
    P, V = pd.DataFrame(P), pd.DataFrame(V); P = P[(P.index >= "2004-01-01") & (P.index <= PS.END)]; V = V.reindex(P.index); R = P.pct_change(); R = R.where(R.abs() < 1.0)
    return P, V, R, cls


def port(sig, grp, P, V, R):
    """sig：DataFrame（每市場訊號，月尾 t）；回傳扣成本月回報（等權）同逐市場。"""
    cols = list(grp); W = (sig[cols] * (PS.TV / V[cols])).clip(-5, 5); Wl = W.shift(1); S = Wl * R[cols] - (Wl - Wl.shift(1)).abs() * PS.COST; S = S[S.index >= PS.START]
    return S.mean(axis=1).dropna(), S


def ols(y, x):
    d = pd.concat([y, x], axis=1).dropna(); Y = d.iloc[:, 0].values; X = np.column_stack([np.ones(len(d)), d.iloc[:, 1].values]); b = np.linalg.lstsq(X, Y, rcond=None)[0]; e = Y - X @ b
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * (e @ e) / (len(Y) - 2)); return float(b[0]), float(b[0] / se[0]), float(b[1])


def main():
    P, V, R, cls = data(); g12 = np.sign(P["黃金"] / P["黃金"].shift(12) - 1); g10 = np.sign(P["黃金"] / P["黃金"].rolling(10).mean() - 1); own = np.sign(P / P.shift(12) - 1); sh = PS.sh
    def lead(g, grp):
        return pd.DataFrame({n: g * d for n, d in grp.items()})
    def al(L, O):
        a, t, b = ols(L, O); h = len(L) // 2; a1, t1, _ = ols(L.iloc[:h], O.reindex(L.index).iloc[:h]); a2, t2, _ = ols(L.iloc[h:], O.reindex(L.index).iloc[h:]); return a, t, b, a1, t1, a2, t2
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    Lr, Lm = port(lead(g12, REL), REL, P, V, R); Or, Om = port(own, REL, P, V, R); a, t, b, a1, t1, a2, t2 = al(Lr, Or)
    v40 = "✅ 支持" if a > 0 and t >= 2 and a1 > 0 and a2 > 0 else ("❌ 證偽" if a <= 0 else "未能判斷")
    out = ["# #1540–#1542：假設 H10 黃金帶頭（2006–2026，月度）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；黃金訊號＝過去 12 個月回報正負；相關組：{'、'.join(f'{n}{chr(65291) if d > 0 else chr(8722)}' for n, d in REL.items())}；每個市場按 60 日波幅調到年化 10%；成本每單位換手 0.05%；只讀研究",
           f"- 黃金訊號同各市場自己訊號（按預定方向）一致嘅月份比例：" + "、".join(f"{n} {100 * ((g12 * d == own[n])[P.index >= PS.START]).mean():.0f}%" for n, d in REL.items()), "",
           "## #1540 主測試：相關組", "", "| 組合 | 每月平均（t） | Sharpe | 前半／後半 | 2021–26 | 最大回撤 |", "|---|---|---|---|---|---|"]
    Cr = (Lr + Or) / 2
    for lab, x in (("黃金帶頭", Lr), ("自己訊號（標準趨勢）", Or), ("各半合併", Cr)):
        h1, h2 = PS.halves(x); out.append(f"| {lab} | {pc(x.mean())}（t {PM.tstat(x):+.2f}） | {sh(x):.2f} | {sh(h1):.2f}／{sh(h2):.2f} | {sh(x[x.index.year >= 2021]):.2f} | {100 * PS.mdd(x):.1f}% |")
    out += ["", f"- 張成迴歸（黃金帶頭 對 自己訊號）：alpha {pc(a)}（t {t:+.2f}），beta {b:.2f}；前半 alpha {pc(a1)}（t {t1:+.2f}）、後半 {pc(a2)}（t {t2:+.2f}）", f"- 判決：**{v40}**", "",
            "## #1541 一般有效性", "", "| 檢查 | 結果 |", "|---|---|"]
    npos = 0
    for n in REL:
        x, y = Lm[n].dropna(), Om[n].dropna(); aa, tt, bb = ols(x, y); npos += aa > 0; out.append(f"| (a) {n}：alpha | {pc(aa)}（t {tt:+.2f}），beta {bb:.2f}；黃金帶頭 Sharpe {sh(x):.2f} 對 自己 {sh(y):.2f} |")
    Lu, _ = port(lead(g12, USD), USD, P, V, R); Ou, _ = port(own, USD, P, V, R); au, tu, bu = ols(Lu, Ou); rec = Lr.index.year >= 2021; ar, tr_, _ = ols(Lr[rec], Or[rec]); L10, _ = port(lead(g10, REL), REL, P, V, R); a10, t10, _ = ols(L10, Or)
    out += [f"| (a) 小計 | alpha 為正 {npos}／7 → {'✓' if npos >= 5 else '✗'} |", f"| (b) 美元組（EURUSD＋、GBPUSD＋、USDCHF−、USDJPY−） | alpha {pc(au)}（t {tu:+.2f}），Sharpe {sh(Lu):.2f} 對 自己 {sh(Ou):.2f} → {'✓' if au > 0 else '✗'} |",
            f"| (c) 2021–26 相關組 | alpha {pc(ar)}（t {tr_:+.2f}） → {'✓' if ar > 0 else '✗'} |", f"| (d) 換訊號（黃金對 10 個月均線） | alpha {pc(a10)}（t {t10:+.2f}），Sharpe {sh(L10):.2f} → {'✓' if a10 > 0 else '✗'} |"]
    PL = {n: 1 for n in P.columns if cls[n] in ("股指", "債")}; Lp, _ = port(lead(g12, PL), PL, P, V, R); Op, _ = port(own, PL, P, V, R); ap, tp, _ = ols(Lp, Op)
    ok41 = npos >= 5 and au > 0 and ar > 0 and a10 > 0
    out += [f"| 對照組（{len(PL)} 個股指同債；描述性） | alpha {pc(ap)}（t {tp:+.2f}），Sharpe {sh(Lp):.2f} 對 自己 {sh(Op):.2f}{'；⚠ 對照組都顯著，效應唔係相關市場獨有' if tp >= 2 else ''} |", "", f"- 判決：**{'✅ 過' if ok41 else '❌ 未過'}**", ""]
    h1, h2 = PS.halves(Lr); s = (sh(Lr), sh(h1), sh(h2), sh(Lr[rec])); ok42 = s[0] >= 0.5 and s[1] > 0.3 and s[2] > 0.3 and s[3] > 0.5 and s[0] > sh(Or)
    Lb, _ = port(lead(g12, {n: REL[n] for n in BROKER}), {n: REL[n] for n in BROKER}, P, V, R); Ob, _ = port(own, BROKER, P, V, R)
    out += ["## #1542 賺唔賺錢", "", f"- 黃金帶頭組合：Sharpe {s[0]:.2f}、前後半 {s[1]:.2f}／{s[2]:.2f}、2021–26 {s[3]:.2f}；自己訊號組合 Sharpe {sh(Or):.2f} → **{'✅ 合格' if ok42 else '❌ 唔合格'}**",
            f"- 券商有嘅 4 個（白銀、澳元、紐元、加元；描述性）：黃金帶頭 Sharpe {sh(Lb):.2f}（2021–26 {sh(Lb[Lb.index.year >= 2021]):.2f}）對 自己訊號 {sh(Ob):.2f}", "",
            "### 黃金方向轉變之後（描述性）", "", "| 轉變月 | 新方向 | 相關組之後 1 個月 | 3 個月 | 6 個月（已按方向同波幅調整，順新方向為正） |", "|---|---|---|---|---|"]
    Y = pd.DataFrame({n: d * R[n] * (PS.TV / V[n]).shift(1) for n, d in REL.items()}).mean(axis=1); gs = g12[g12.index >= PS.START]; ev = []
    for i in range(1, len(gs)):
        if gs.iloc[i] != gs.iloc[i - 1] and gs.iloc[i] != 0 and gs.iloc[i - 1] != 0:
            d = gs.index[i]; k = Y.index.get_loc(d); f = [gs.iloc[i] * Y.iloc[k + 1:k + 1 + m].sum() if k + m < len(Y) else np.nan for m in (1, 3, 6)]; ev.append(f); out.append(f"| {d:%Y-%m} | {'升' if gs.iloc[i] > 0 else '跌'} | {pc(f[0])} | {pc(f[1])} | {pc(f[2])} |")
    E = np.array(ev, float)
    if len(E):
        out.append(f"| 平均（{len(E)} 次） | | {pc(np.nanmean(E[:, 0]))} | {pc(np.nanmean(E[:, 1]))} | {pc(np.nanmean(E[:, 2]))} |")
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
