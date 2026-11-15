"""[IDEAS #1567–#1568] 假設 H16：金融期貨（利率、股指）持倉擠擁時趨勢回報較低——用 #1558 冇用過嘅六個市場再驗證。定義同 #1558。
用法：python3 research/strategy_search/crowd_fin_1567.py → CROWD_FIN_1567.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import crowd_1558 as CW   # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "CROWD_FIN_1567.md")
NEW = {"美債 2 年": (["042601"], "ZT=F", "利率"), "美債 5 年": (["044601"], "ZF=F", "利率"), "美債超長期": (["020604"], "UB=F", "利率"),
       "道指": (["124603", "124601"], "^DJI", "股指"), "羅素 2000": (["239742", "23977A"], "^RUT", "股指"), "日經（CME）": (["240741"], "^N225", "股指")}
OLD = {"標普 500": (["13874A", "138741"], "^GSPC", "股指"), "納指 100": (["209742", "209741"], "^NDX", "股指"), "美債 10 年": (["043602"], "ZN=F", "利率"), "美債 30 年": (["020601"], "ZB=F", "利率")}
END, TV, COST = CW.END, CW.TV, CW.COST
sh, ts = CW.sh, CW.ts


def build(M):
    C = CW.cot(); EX, SIG, VOL, CR, cls = {}, {}, {}, {}, {}
    for name, (codes, tk, c) in M.items():
        s = PM.series(tk)
        if s is None:
            print("冇價", name); continue
        s = s[s > 0]; net = None
        for code in codes:
            x = C[C.code == code].drop_duplicates("date").set_index("date").net.sort_index(); net = x if net is None else pd.concat([net, x[~x.index.isin(net.index)]]).sort_index()
        net = net.dropna(); pm = s.resample("ME").last(); pm = pm[pm.index <= END]; sig = np.sign(pm / pm.shift(12) - 1); vol = (s.pct_change().rolling(60).std() * np.sqrt(252)).resample("ME").last().reindex(pm.index); cr = pd.Series(np.nan, index=pm.index)
        for t in pm.index:
            q = net[(net.index <= t - pd.Timedelta(days=4))]
            if not len(q) or (t - q.index[-1]).days > 45:
                continue
            w = q[q.index > q.index[-1] - pd.Timedelta(days=3 * 365)]
            if len(w) < 50 or pd.isna(sig[t]) or sig[t] == 0:
                continue
            pct = float((w.iloc[:-1] < w.iloc[-1]).mean()); cr[t] = 1.0 if ((sig[t] > 0 and pct >= 0.8) or (sig[t] < 0 and pct <= 0.2)) else 0.0
        EX[name] = pm.pct_change(fill_method=None); SIG[name] = sig; VOL[name] = vol; CR[name] = cr; cls[name] = c
    EX, SIG, VOL, CR = (pd.DataFrame(x) for x in (EX, SIG, VOL, CR)); W = (SIG * (TV / VOL)).clip(-5, 5); Y = (W.shift(1) * EX).where(CR.shift(1).notna()).dropna(how="all"); K = CR.shift(1).reindex(Y.index)
    return EX, W, CR, Y, K, cls


def spread(Y, K, cc):
    a = Y[cc].where(K[cc] == 0).mean(axis=1); b = Y[cc].where(K[cc] == 1).mean(axis=1); return (a - b).dropna(), a, b


def money(EX, W, CR, Y):
    def net(Wx):
        S = Wx.shift(1) * EX - (Wx.shift(1) - Wx.shift(2)).abs().fillna(0) * COST; return S.reindex(Y.index).where(Y.notna()).mean(axis=1).dropna()
    return net(W.where(CR == 0, 0.0).where(CR.notna())), net(W.where(CR.notna()))


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    EX, W, CR, Y, K, cls = build(NEW); cols = list(Y.columns); D, a, b = spread(Y, K, cols); h = len(D) // 2; ra = [k for k in cols if cls[k] == "利率"]; eq = [k for k in cols if cls[k] == "股指"]; Dr, _, _ = spread(Y, K, ra); De, _, _ = spread(Y, K, eq); D10 = D[D.index >= "2016-11-01"]
    ok = D.mean() > 0 and ts(D) >= 2 and Dr.mean() > 0 and De.mean() > 0 and D10.mean() > 0; v = "✅ 支持" if ok else ("❌ 證偽" if D.mean() <= 0 else "未能判斷")
    out = ["# #1567–#1568：假設 H16 金融期貨持倉擠擁（六個新市場）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；定義同 #1558；各市場起始月：" + "、".join(f"{c} {Y[c].dropna().index[0]:%Y-%m}" for c in cols) + f"；擠擁佔 {100 * (K == 1).sum().sum() / K.notna().sum().sum():.0f}%；只讀研究", "",
           "## #1567 主測試", "", "| 組別 | 下個月趨勢回報（t） |", "|---|---|", f"| 唔擠擁 | {pc(a.mean())}（t {ts(a):+.2f}） |", f"| 擠擁 | {pc(b.mean())}（t {ts(b):+.2f}） |", f"| 差價，{len(D)} 個月 | {pc(D.mean())}（t {ts(D):+.2f}） |", "",
           f"- 前半 {pc(D.iloc[:h].mean())}（t {ts(D.iloc[:h]):+.2f}）、後半 {pc(D.iloc[h:].mean())}（t {ts(D.iloc[h:]):+.2f}）；最近 10 年 {pc(D10.mean())}（t {ts(D10):+.2f}）", f"- 利率組差價 {pc(Dr.mean())}（t {ts(Dr):+.2f}）；股指組差價 {pc(De.mean())}（t {ts(De):+.2f}）", f"- 判決：**{v}**", "", "| 市場 | 唔擠擁 | 擠擁 |", "|---|---|---|"]
    for k in cols:
        y0, y1 = Y[k][K[k] == 0], Y[k][K[k] == 1]; out.append(f"| {k} | {pc(y0.mean())}（{len(y0)} 個月） | {pc(y1.mean())}（{len(y1)} 個月） |")
    Sc, Su = money(EX, W, CR, Y); h2 = len(Sc) // 2; f = lambda x: (sh(x), sh(x.iloc[:h2]), sh(x.iloc[h2:]), sh(x[x.index >= "2016-11-01"]))  # noqa: E731
    s, u = f(Sc), f(Su); ok68 = s[0] >= 0.5 and s[1] > 0.3 and s[2] > 0.3 and s[3] > 0.5 and s[0] >= u[0] + 0.1
    out += ["", "## #1568 賺唔賺錢（六個新市場，扣成本）", "", "| 組合 | 每月平均（t） | Sharpe | 前半／後半 | 最近 10 年 |", "|---|---|---|---|---|", f"| 擠擁就唔做 | {pc(Sc.mean())}（t {ts(Sc):+.2f}） | {s[0]:.2f} | {s[1]:.2f}／{s[2]:.2f} | {s[3]:.2f} |",
            f"| 一律做趨勢 | {pc(Su.mean())}（t {ts(Su):+.2f}） | {u[0]:.2f} | {u[1]:.2f}／{u[2]:.2f} | {u[3]:.2f} |", "", f"- 判決：**{'✅ 合格' if ok68 else '❌ 唔合格'}**", ""]
    EX2, W2, CR2, Y2, K2, _ = build({**OLD, **NEW}); D2, _, _ = spread(Y2, K2, list(Y2.columns)); Sc2, Su2 = money(EX2, W2, CR2, Y2)
    out += ["## 連同 #1558 四個金融期貨（十個市場；描述性，包括已睇過嘅樣本）", "", f"- 差價 {pc(D2.mean())}（t {ts(D2):+.2f}）；最近 10 年 {pc(D2[D2.index >= '2016-11-01'].mean())}（t {ts(D2[D2.index >= '2016-11-01']):+.2f}）", f"- 擠擁就唔做 Sharpe {sh(Sc2):.2f}（最近 10 年 {sh(Sc2[Sc2.index >= '2016-11-01']):.2f}）；一律做趨勢 {sh(Su2):.2f}（最近 10 年 {sh(Su2[Su2.index >= '2016-11-01']):.2f}）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
