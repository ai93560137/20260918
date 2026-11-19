"""[IDEAS #1554–#1557] 假設 H12：基本面確認嘅趨勢（黃金、白銀＋G10 九隻貨幣）；另加持倉擠擁（黃金、白銀 COT）。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/confirm_1554.py → CONFIRM_1554.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import decay_1551 as DK         # noqa: E402
import goldlead_oos_1543 as GO  # noqa: E402

OUT = os.path.join(HERE, "CONFIRM_1554.md")
END, TV, COST = "2026-10-31", 0.10, 0.0005
NAMES = {"AUD": "澳元", "NZD": "紐元", "GBP": "英鎊", "EUR": "歐元", "CAD": "加元", "CHF": "瑞郎", "JPY": "日圓", "NOK": "挪威克朗", "SEK": "瑞典克朗"}


def rate(c):
    d = pd.read_csv(os.path.join(GO.MD, f"fred_IR3TIB01{c}M156N.csv"), index_col=0, parse_dates=True).iloc[:, 0]; d = pd.to_numeric(d, errors="coerce").dropna(); d.index = d.index + pd.offsets.MonthEnd(0); return d


def build():
    EX, SIG, FUN, VOL = {}, {}, {}, {}; us = rate("US")
    for c, (sid, sgn, rc) in DK.FXQ.items():
        p = GO.fred(sid); p = p if sgn > 0 else 1 / p; pm = p.resample("ME").last(); df = (rate(rc) - us).reindex(pm.index); dfl = df.shift(1); ex = pm.pct_change(fill_method=None) + dfl / 1200
        n = NAMES[c]; EX[n] = ex; SIG[n] = np.sign(ex.rolling(12).sum()); FUN[n] = np.sign(dfl - dfl.shift(12)); VOL[n] = (p.pct_change().rolling(60).std() * np.sqrt(252)).resample("ME").last()
    ry = GO.fred("DFII10").resample("ME").last()
    for n, s in (("黃金", GO.stq("xauusd")), ("白銀", GO.stq("xagusd"))):
        pm = s.resample("ME").last(); EX[n] = pm.pct_change(fill_method=None); SIG[n] = np.sign(pm / pm.shift(12) - 1); FUN[n] = -np.sign(ry - ry.shift(12)).reindex(pm.index); VOL[n] = (s.pct_change().rolling(60).std() * np.sqrt(252)).resample("ME").last()
    f = lambda d: pd.DataFrame(d)[lambda x: (x.index >= "1986-12-31") & (x.index <= END)]  # noqa: E731
    return f(EX), f(SIG), f(FUN), f(VOL)


def sh(x):
    x = x.dropna(); return float(x.mean() / x.std() * np.sqrt(12)) if len(x) > 12 and x.std() > 0 else float("nan")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 12 and x.std() > 0 else float("nan")


def spread(Y, C, cols):
    a = Y[cols].where(C[cols] == 1).mean(axis=1); b = Y[cols].where(C[cols] == -1).mean(axis=1); return (a - b).dropna(), a, b


def cot(EX, SIG, VOL):
    d = pd.read_csv(os.path.join(GO.MD, "cot_gold_silver.csv"), parse_dates=[0]); d.columns = ["date", "code", "oi", "ml", "ms"] + list(d.columns[5:]); rows = []
    for n, code in (("黃金", 88691), ("白銀", 84691)):
        x = d[d.code.astype(int) == code].set_index("date").sort_index(); net = (x.ml - x.ms) / x.oi; pct = net.rolling(156).apply(lambda w: (w[:-1] < w[-1]).mean(), raw=True).dropna()
        for t in EX.index[:-1]:
            q = pct[pct.index <= t - pd.Timedelta(days=4)]
            if not len(q) or (t - q.index[-1]).days > 20 or pd.isna(SIG.loc[t, n]) or SIG.loc[t, n] == 0:
                continue
            t1 = t + pd.offsets.MonthEnd(1); sg = SIG.loc[t, n]; y = sg * EX.loc[t1, n] * TV / VOL.loc[t, n]; rows.append((n, t1, y, bool((sg > 0 and q.iloc[-1] >= 0.8) or (sg < 0 and q.iloc[-1] <= 0.2))))
    return pd.DataFrame(rows, columns=["m", "t", "y", "crowd"])


def main():
    EX, SIG, FUN, VOL = build(); W = (SIG * (TV / VOL)).clip(-5, 5); Y = W.shift(1) * EX; C = (SIG * FUN).replace(0, np.nan).shift(1); Y = Y[Y.index >= "1987-01-31"]; C = C.reindex(Y.index); cols = list(Y.columns); met = ["黃金", "白銀"]; fx = [c for c in cols if c not in met]
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    D, a, b = spread(Y, C, cols); h = len(D) // 2; ok = D.mean() > 0 and ts(D) >= 2 and D.iloc[:h].mean() > 0 and D.iloc[h:].mean() > 0; v54 = "✅ 支持" if ok else ("❌ 證偽" if D.mean() <= 0 else "未能判斷")
    out = ["# #1554–#1557：假設 H12 基本面確認嘅趨勢", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；11 個市場：黃金、白銀（實質利率）＋G10 九隻貨幣（息差）；每個市場起始月：" + "、".join(f"{c} {C[c].dropna().index[0]:%Y-%m}" for c in cols) + "；只讀研究",
           f"- 「有確認」佔所有市場月份 {100 * (C == 1).sum().sum() / C.notna().sum().sum():.0f}%", "", "## #1554 主測試", "", "| 組別 | 每月平均趨勢回報（t） | Sharpe |", "|---|---|---|",
           f"| 有確認 | {pc(a.mean())}（t {ts(a):+.2f}） | {sh(a):.2f} |", f"| 冇確認 | {pc(b.mean())}（t {ts(b):+.2f}） | {sh(b):.2f} |", f"| 差價（有 − 冇），{len(D)} 個月 | {pc(D.mean())}（t {ts(D):+.2f}） | {sh(D):.2f} |", "",
           f"- 前半 {pc(D.iloc[:h].mean())}（t {ts(D.iloc[:h]):+.2f}）、後半 {pc(D.iloc[h:].mean())}（t {ts(D.iloc[h:]):+.2f}）", f"- 判決：**{v54}**", "", "## #1555 一般有效性", "", "| 檢查 | 結果 |", "|---|---|"]
    Dm, _, _ = spread(Y, C, met); Df, _, _ = spread(Y, C, fx); n7 = 0
    # 貴金屬組只得兩個市場，兩個同一個基本面 → 用「有確認月份」對「冇確認月份」嘅平均差
    ym = Y[met].mean(axis=1); cm = C["黃金"]; dm = ym[cm == 1].mean() - ym[cm == -1].mean()
    out += [f"| (a) 貴金屬組：有確認月份 − 冇確認月份 | {pc(dm)}（有確認 {int((cm == 1).sum())} 個月 {pc(ym[cm == 1].mean())}；冇確認 {int((cm == -1).sum())} 個月 {pc(ym[cm == -1].mean())}） → {'✓' if dm > 0 else '✗'} |", f"| (b) 貨幣組差價 | {pc(Df.mean())}（t {ts(Df):+.2f}） → {'✓' if Df.mean() > 0 else '✗'} |"]
    for c in cols:
        x1, x0 = Y[c][C[c] == 1], Y[c][C[c] == -1]; n7 += x1.mean() > x0.mean(); out.append(f"| (c) {c} | 有確認 {pc(x1.mean())}（{len(x1)} 個月）；冇確認 {pc(x0.mean())}（{len(x0)} 個月） → {'✓' if x1.mean() > x0.mean() else '✗'} |")
    D10 = D[D.index >= "2016-11-01"]; ok55 = dm > 0 and Df.mean() > 0 and n7 >= 7 and D10.mean() > 0
    out += [f"| (c) 小計 | {n7}／11 → {'✓' if n7 >= 7 else '✗'} |", f"| (d) 最近 10 年差價 | {pc(D10.mean())}（t {ts(D10):+.2f}） → {'✓' if D10.mean() > 0 else '✗'} |", "", f"- 判決：**{'✅ 過' if ok55 else '❌ 未過'}**", ""]
    def net(Wx):
        S = (Wx.shift(1) * EX - (Wx.shift(1) - Wx.shift(2)).abs() * COST)[lambda x: x.index >= "1987-01-31"]; S = S.where(Y.notna()); return S.mean(axis=1).dropna()
    Cn = (SIG * FUN); Sc = net(W.where(Cn == 1, 0.0).where(W.notna())); Su = net(W); h2 = len(Sc) // 2; s = (sh(Sc), sh(Sc.iloc[:h2]), sh(Sc.iloc[h2:]), sh(Sc[Sc.index >= "2016-11-01"])); ok56 = s[0] >= 0.5 and s[1] > 0.3 and s[2] > 0.3 and s[3] > 0.5 and s[0] > sh(Su)
    out += ["## #1556 賺唔賺錢", "", "| 組合（扣成本） | 每月平均（t） | Sharpe | 前半／後半 | 最近 10 年 |", "|---|---|---|---|---|",
            f"| 只做有確認 | {pc(Sc.mean())}（t {ts(Sc):+.2f}） | {s[0]:.2f} | {s[1]:.2f}／{s[2]:.2f} | {s[3]:.2f} |", f"| 一律做趨勢 | {pc(Su.mean())}（t {ts(Su):+.2f}） | {sh(Su):.2f} | {sh(Su.iloc[:h2]):.2f}／{sh(Su.iloc[h2:]):.2f} | {sh(Su[Su.index >= '2016-11-01']):.2f} |", "", f"- 判決：**{'✅ 合格' if ok56 else '❌ 唔合格'}**", ""]
    K = cot(EX, SIG, VOL); x0, x1 = K.y[~K.crowd], K.y[K.crowd]; dd = x0.mean() - x1.mean(); tw = dd / np.sqrt(x0.var(ddof=1) / len(x0) + x1.var(ddof=1) / len(x1)); per = {m: g.y[~g.crowd].mean() - g.y[g.crowd].mean() for m, g in K.groupby("m")}
    ok57 = dd > 0 and tw >= 2 and all(v > 0 for v in per.values()); v57 = "✅ 支持" if ok57 else ("❌ 證偽" if dd <= 0 else "未能判斷")
    out += ["## #1557 持倉擠擁（黃金、白銀）", "", f"- {K.t.min():%Y-%m}–{K.t.max():%Y-%m}；擠擁 {len(x1)} 個市場月份，唔擠擁 {len(x0)} 個", f"- 趨勢回報：唔擠擁 {pc(x0.mean())}、擠擁 {pc(x1.mean())}；差 {pc(dd)}（Welch t {tw:+.2f}）；" + "、".join(f"{m} 差 {pc(v)}" for m, v in per.items()), f"- 判決：**{v57}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
