"""[IDEAS #1561–#1563] 假設 H14：波幅風險溢價（引伸波幅² − 實際波幅²）高嘅時候，之後一個月回報較高；13 個資產。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/vrp_1561.py → VRP_1561.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import goldlead_oos_1543 as GO  # noqa: E402
import premia_1453 as PM        # noqa: E402

OUT = os.path.join(HERE, "VRP_1561.md")
END, TV, COST = "2026-10-31", 0.10, 0.0005
A = [("標普 500", "VIXCLS", "^GSPC", "美國股指"), ("納指 100", "VXNCLS", "^NDX", "美國股指"), ("道指", "VXDCLS", "^DJI", "美國股指"), ("羅素 2000", "RVXCLS", "^RUT", "美國股指"),
     ("新興市場 EEM", "VXEEMCLS", "EEM", "新興股市"), ("巴西 EWZ", "VXEWZCLS", "EWZ", "新興股市"), ("中國 FXI", "VXFXICLS", "FXI", "新興股市"),
     ("黃金", "GVZCLS", "stooq:xauusd", "商品同外匯"), ("白銀", "VXSLVCLS", "stooq:xagusd", "商品同外匯"), ("原油", "OVXCLS", "CL=F", "商品同外匯"), ("歐元", "EVZCLS", "fred:DEXUSEU", "商品同外匯"),
     ("金礦股 GDX", "VXGDXCLS", "GDX", "行業股"), ("能源股 XLE", "VXXLECLS", "XLE", "行業股")]


def px(tk):
    if tk.startswith("stooq:"):
        return GO.stq(tk[6:])
    if tk.startswith("fred:"):
        return GO.fred(tk[5:])
    return PM.series(tk)


def sh(x):
    x = x.dropna(); return float(x.mean() / x.std() * np.sqrt(12)) if len(x) > 12 and x.std() > 0 else float("nan")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 12 and x.std() > 0 else float("nan")


def main():
    R, H, W, cls = {}, {}, {}, {}
    for name, vid, tk, c in A:
        s = px(tk); iv = GO.fred(vid) / 100.0
        if s is None:
            print("冇價", name); continue
        s = s[s > 0]; r = s.pct_change(); rv = (r.rolling(21).std() * np.sqrt(252)).resample("ME").last(); ivm = iv.resample("ME").last(); pm = s.resample("ME").last(); v60 = (r.rolling(60).std() * np.sqrt(252)).resample("ME").last()
        last = iv.index[-1] + pd.offsets.MonthEnd(0); vrp = (ivm ** 2 - rv ** 2).dropna(); vrp = vrp[vrp.index <= min(last, pd.Timestamp(END))]; med = vrp.rolling(24).median().shift(1); h = pd.Series(np.where(vrp > med, 1.0, 0.0), index=vrp.index).where(med.notna())
        w = (TV / v60).clip(upper=5); R[name] = pm.pct_change(fill_method=None); H[name] = h; W[name] = w; cls[name] = c
    R, H, W = pd.DataFrame(R), pd.DataFrame(H), pd.DataFrame(W); R = R[R.index <= END]; H = H.reindex(R.index); W = W.reindex(R.index); Y = W.shift(1) * R; Hl = H.shift(1); Y = Y.where(Hl.notna()); Y = Y.dropna(how="all"); Hl = Hl.reindex(Y.index); cols = list(Y.columns)
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    def spread(cc):
        a = Y[cc].where(Hl[cc] == 1).mean(axis=1); b = Y[cc].where(Hl[cc] == 0).mean(axis=1); return (a - b).dropna(), a, b
    D, a, b = spread(cols); h = len(D) // 2; ok = D.mean() > 0 and ts(D) >= 2 and D.iloc[:h].mean() > 0 and D.iloc[h:].mean() > 0; v = "✅ 支持" if ok else ("❌ 證偽" if D.mean() <= 0 else "未能判斷")
    out = ["# #1561–#1563：假設 H14 波幅風險溢價預測回報", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；各資產起始月：" + "、".join(f"{c} {Y[c].dropna().index[0]:%Y-%m}–{Y[c].dropna().index[-1]:%Y-%m}" for c in cols) + "；只讀研究",
           f"- 「高 VRP」佔 {100 * (Hl == 1).sum().sum() / Hl.notna().sum().sum():.0f}% 嘅資產月份", "", "## #1561 主測試", "", "| 組別 | 下個月回報（波幅調整；t） | Sharpe |", "|---|---|---|",
           f"| 高 VRP | {pc(a.mean())}（t {ts(a):+.2f}） | {sh(a):.2f} |", f"| 低 VRP | {pc(b.mean())}（t {ts(b):+.2f}） | {sh(b):.2f} |", f"| 差價（高 − 低），{len(D)} 個月 | {pc(D.mean())}（t {ts(D):+.2f}） | {sh(D):.2f} |", "",
           f"- 前半 {pc(D.iloc[:h].mean())}（t {ts(D.iloc[:h]):+.2f}）、後半 {pc(D.iloc[h:].mean())}（t {ts(D.iloc[h:]):+.2f}）", f"- 判決：**{v}**", "", "## #1562 一般有效性", "", "| 檢查 | 結果 |", "|---|---|"]
    nc = 0
    for c in ("美國股指", "新興股市", "商品同外匯", "行業股"):
        cc = [k for k in cols if cls[k] == c]; y1 = Y[cc].where(Hl[cc] == 1).stack().mean(); y0 = Y[cc].where(Hl[cc] == 0).stack().mean(); nc += y1 > y0; out.append(f"| (a) {c}（{len(cc)}） | 高 {pc(y1)}、低 {pc(y0)} → {'✓' if y1 > y0 else '✗'} |")
    na = 0
    for k in cols:
        y1, y0 = Y[k][Hl[k] == 1], Y[k][Hl[k] == 0]; na += y1.mean() > y0.mean(); out.append(f"| (b) {k} | 高 {pc(y1.mean())}（{len(y1)} 個月）、低 {pc(y0.mean())}（{len(y0)} 個月） → {'✓' if y1.mean() > y0.mean() else '✗'} |")
    D10 = D[D.index >= "2016-11-01"]; nus = [k for k in cols if cls[k] != "美國股指"]; Dn, _, _ = spread(nus); ok62 = nc >= 3 and na >= 0.6 * len(cols) and D10.mean() >= D.mean() / 2 and Dn.mean() > 0
    out += [f"| (a) 小計 | {nc}／4 → {'✓' if nc >= 3 else '✗'} |", f"| (b) 小計 | {na}／{len(cols)} → {'✓' if na >= 0.6 * len(cols) else '✗'} |", f"| (c) 最近 10 年差價 | {pc(D10.mean())}（t {ts(D10):+.2f}）；全期一半＝{pc(D.mean() / 2)} → {'✓' if D10.mean() >= D.mean() / 2 else '✗'} |",
            f"| (d) 剔走美國股指 | {pc(Dn.mean())}（t {ts(Dn):+.2f}） → {'✓' if Dn.mean() > 0 else '✗'} |", "", f"- 判決：**{'✅ 過' if ok62 else '❌ 未過'}**", ""]
    Wc = (W * H).where(H.notna()); Wb = W.where(H.notna())
    def net(Wx):
        S = Wx.shift(1) * R - (Wx.shift(1) - Wx.shift(2)).abs().fillna(0) * COST; return S.reindex(Y.index).mean(axis=1).dropna()
    Sc, Sb = net(Wc), net(Wb); h2 = len(Sc) // 2; s = (sh(Sc), sh(Sc.iloc[:h2]), sh(Sc.iloc[h2:]), sh(Sc[Sc.index >= "2016-11-01"])); ok63 = s[0] >= 0.5 and s[1] > 0.3 and s[2] > 0.3 and s[3] > 0.5 and s[0] >= sh(Sb) + 0.1
    out += ["## #1563 賺唔賺錢", "", "| 組合（扣成本） | 每月平均（t） | Sharpe | 前半／後半 | 最近 10 年 |", "|---|---|---|---|---|",
            f"| VRP 高先持有 | {pc(Sc.mean())}（t {ts(Sc):+.2f}） | {s[0]:.2f} | {s[1]:.2f}／{s[2]:.2f} | {s[3]:.2f} |", f"| 一直持有 | {pc(Sb.mean())}（t {ts(Sb):+.2f}） | {sh(Sb):.2f} | {sh(Sb.iloc[:h2]):.2f}／{sh(Sb.iloc[h2:]):.2f} | {sh(Sb[Sb.index >= '2016-11-01']):.2f} |", "", f"- 判決：**{'✅ 合格' if ok63 else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
