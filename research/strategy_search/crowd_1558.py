"""[IDEAS #1558–#1560] 假設 H13：投機盤（CFTC 非商業）淨持倉喺趨勢方向擠擁時，之後一個月趨勢回報較低；24 個期貨市場。
數據：GCS xau/research/cot/legacy_fut.csv（scripts/fetch_cot_all.py 經 Actions 下載）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/crowd_1558.py → CROWD_1558.md"""
import datetime as dt
import os
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import direction_1445 as DR     # noqa: E402
import goldlead_oos_1543 as GO  # noqa: E402
import premia_1453 as PM        # noqa: E402

OUT = os.path.join(HERE, "CROWD_1558.md")
CACHE = "/tmp/cot_legacy_fut.csv"
END, TV, COST = "2026-10-31", 0.10, 0.0005
# 市場 → (CFTC 合約代號（先後次序＝優先）, 價格來源, 類別)。外匯一律用「美元／外幣」方向（同期貨一樣），所以唔使反轉。跑之前定死。
M = {"黃金": (["088691"], "stooq:xauusd", "金屬"), "白銀": (["084691"], "stooq:xagusd", "金屬"), "銅": (["085692", "085691"], "mk:銅", "金屬"), "鉑": (["076651"], "mk:鉑", "金屬"), "鈀": (["075651"], "mk:鈀", "金屬"),
     "原油": (["067651"], "mk:原油", "能源＋農產品"), "天然氣": (["023651"], "mk:天然氣", "能源＋農產品"), "粟米": (["002602", "002601"], "mk:粟米", "能源＋農產品"), "小麥": (["001602", "001601"], "mk:小麥", "能源＋農產品"),
     "大豆": (["005602", "005601"], "mk:大豆", "能源＋農產品"), "糖": (["080732"], "mk:糖", "能源＋農產品"), "咖啡": (["083731"], "mk:咖啡", "能源＋農產品"),
     "歐元": (["099741"], "fred:DEXUSEU:1", "外匯"), "英鎊": (["096742"], "fred:DEXUSUK:1", "外匯"), "日圓": (["097741"], "fred:DEXJPUS:-1", "外匯"), "瑞郎": (["092741"], "fred:DEXSZUS:-1", "外匯"), "加元": (["090741"], "fred:DEXCAUS:-1", "外匯"),
     "澳元": (["232741"], "fred:DEXUSAL:1", "外匯"), "紐元": (["112741"], "fred:DEXUSNZ:1", "外匯"),
     "標普 500": (["13874A", "138741"], "mk:標普 500", "股指＋債"), "納指 100": (["209742", "209741"], "mk:納指 100", "股指＋債"), "美債 10 年": (["043602"], "mk:美債 10 年期貨", "股指＋債"), "美債 30 年": (["020601"], "mk:美債 30 年期貨", "股指＋債"),
     "比特幣": (["133741"], "mk:比特幣", "加密")}


def cot():
    if not os.path.exists(CACHE):
        with open(CACHE, "w") as fh:
            subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "scripts", "gcp_agent.py"), "cat", "--object", "xau/research/cot/legacy_fut.csv"], stdout=fh, check=True)
    d = pd.read_csv(CACHE, dtype={"code": str}, parse_dates=["date"]); d["net"] = (d.nc_long - d.nc_short) / d.oi.where(d.oi > 0); return d


def price(src):
    if src.startswith("stooq:"):
        return GO.stq(src[6:])
    if src.startswith("fred:"):
        _, sid, sg = src.split(":"); p = GO.fred(sid); return p if sg == "1" else 1 / p
    tk = {n: t for _, n, t, _ in DR.MK}; return PM.series(tk[src[3:]])


def sh(x):
    x = x.dropna(); return float(x.mean() / x.std() * np.sqrt(12)) if len(x) > 12 and x.std() > 0 else float("nan")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 12 and x.std() > 0 else float("nan")


def main():
    C = cot(); EX, SIG, VOL, CR, cls = {}, {}, {}, {}, {}
    for name, (codes, src, c) in M.items():
        s = price(src)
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
    EX, SIG, VOL, CR = (pd.DataFrame(x) for x in (EX, SIG, VOL, CR)); W = (SIG * (TV / VOL)).clip(-5, 5); Y = (W.shift(1) * EX).where(CR.shift(1).notna()).dropna(how="all"); K = CR.shift(1).reindex(Y.index); cols = list(Y.columns); pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    def spread(cc):
        a = Y[cc].where(K[cc] == 0).mean(axis=1); b = Y[cc].where(K[cc] == 1).mean(axis=1); return (a - b).dropna(), a, b
    D, a, b = spread(cols); h = len(D) // 2; ok = D.mean() > 0 and ts(D) >= 2 and D.iloc[:h].mean() > 0 and D.iloc[h:].mean() > 0; v = "✅ 支持" if ok else ("❌ 證偽" if D.mean() <= 0 else "未能判斷")
    out = ["# #1558–#1560：假設 H13 持倉擠擁同趨勢回報（24 個期貨市場）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；CFTC Legacy 期貨每週持倉；擠擁＝非商業淨持倉÷未平倉合約喺過去 3 年嘅百分位，升勢 ≥ 80% 或跌勢 ≤ 20%；只讀研究",
           "- 各市場起始月：" + "、".join(f"{c} {Y[c].dropna().index[0]:%Y-%m}" for c in cols), f"- 「擠擁」佔 {100 * (K == 1).sum().sum() / K.notna().sum().sum():.0f}% 嘅市場月份", "", "## #1558 主測試", "", "| 組別 | 下個月趨勢回報（t） | Sharpe |", "|---|---|---|",
           f"| 唔擠擁 | {pc(a.mean())}（t {ts(a):+.2f}） | {sh(a):.2f} |", f"| 擠擁 | {pc(b.mean())}（t {ts(b):+.2f}） | {sh(b):.2f} |", f"| 差價（唔擠擁 − 擠擁），{len(D)} 個月 | {pc(D.mean())}（t {ts(D):+.2f}） | {sh(D):.2f} |", "",
           f"- 前半 {pc(D.iloc[:h].mean())}（t {ts(D.iloc[:h]):+.2f}）、後半 {pc(D.iloc[h:].mean())}（t {ts(D.iloc[h:]):+.2f}）", f"- 判決：**{v}**", "", "## #1559 一般有效性", "", "| 檢查 | 結果 |", "|---|---|"]
    nc = 0
    for c in ("金屬", "能源＋農產品", "外匯", "股指＋債"):
        cc = [k for k in cols if cls[k] == c]; d, _, _ = spread(cc); nc += d.mean() > 0; out.append(f"| (a) {c}（{len(cc)}） | 差價 {pc(d.mean())}（t {ts(d):+.2f}） → {'✓' if d.mean() > 0 else '✗'} |")
    na = 0
    for k in cols:
        y0, y1 = Y[k][K[k] == 0], Y[k][K[k] == 1]; na += y0.mean() > y1.mean(); out.append(f"| (b) {k} | 唔擠擁 {pc(y0.mean())}（{len(y0)}）、擠擁 {pc(y1.mean())}（{len(y1)}） → {'✓' if y0.mean() > y1.mean() else '✗'} |")
    D10 = D[D.index >= "2016-11-01"]; Dx, _, _ = spread([k for k in cols if k not in ("黃金", "白銀")]); ok59 = nc >= 3 and na >= 0.6 * len(cols) and D10.mean() >= D.mean() / 2 and D.mean() > 0 and Dx.mean() > 0
    out += [f"| (a) 小計 | {nc}／4 → {'✓' if nc >= 3 else '✗'} |", f"| (b) 小計 | {na}／{len(cols)} → {'✓' if na >= 0.6 * len(cols) else '✗'} |", f"| (c) 最近 10 年差價 | {pc(D10.mean())}（t {ts(D10):+.2f}）；全期一半＝{pc(D.mean() / 2)} → {'✓' if (D10.mean() >= D.mean() / 2 and D.mean() > 0) else '✗'} |",
            f"| (d) 剔走黃金、白銀 | {pc(Dx.mean())}（t {ts(Dx):+.2f}） → {'✓' if Dx.mean() > 0 else '✗'} |", "", f"- 判決：**{'✅ 過' if ok59 else '❌ 未過'}**", ""]
    def net(Wx):
        S = Wx.shift(1) * EX - (Wx.shift(1) - Wx.shift(2)).abs().fillna(0) * COST; return S.reindex(Y.index).where(Y.notna()).mean(axis=1).dropna()
    Su = net(W.where(CR.notna())); Sc = net(W.where(CR == 0, 0.0).where(CR.notna())); Sr = net((W * (1 - 2 * CR)).where(CR.notna())); h2 = len(Sc) // 2; f = lambda x: (sh(x), sh(x.iloc[:h2]), sh(x.iloc[h2:]), sh(x[x.index >= "2016-11-01"]))  # noqa: E731
    s = f(Sc); ok60 = s[0] >= 0.5 and s[1] > 0.3 and s[2] > 0.3 and s[3] > 0.5 and s[0] >= sh(Su) + 0.1
    out += ["## #1560 賺唔賺錢", "", "| 組合（扣成本） | 每月平均（t） | Sharpe | 前半／後半 | 最近 10 年 |", "|---|---|---|---|---|"]
    for lab, x in (("擠擁就唔做", Sc), ("一律做趨勢", Su), ("擠擁就反向（描述性）", Sr)):
        q = f(x); out.append(f"| {lab} | {pc(x.mean())}（t {ts(x):+.2f}） | {q[0]:.2f} | {q[1]:.2f}／{q[2]:.2f} | {q[3]:.2f} |")
    out += ["", f"- 判決：**{'✅ 合格' if ok60 else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
