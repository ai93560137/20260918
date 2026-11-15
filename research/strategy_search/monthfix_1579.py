"""[IDEAS #1579–#1581] 假設 H21：月尾倫敦 16:00 定盤前對沖盤——當月股市跑贏美股嘅國家，貨幣喺月尾定盤前走弱。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/monthfix_1579.py → MONTHFIX_1579.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "MONTHFIX_1579.md")
# 貨幣對: (指數, 外幣回報方向〔+1＝貨幣對升＝外幣升〕, 每個來回成本)
PAIRS = {"EURUSD": ("^GDAXI", 1, 0.00008), "USDJPY": ("^N225", -1, 0.00008), "GBPUSD": ("^FTSE", 1, 0.00008), "AUDUSD": ("^AXJO", 1, 0.00008),
         "USDCAD": ("^GSPTSE", -1, 0.00010), "USDCHF": ("^SSMI", -1, 0.00010), "NZDUSD": ("^NZ50", 1, 0.00010)}
MAIN = (12, 13, 14, 15)


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def mtd(px, day):
    """上月尾收市 → day 之前最後一個收市嘅回報。"""
    a = px[px.index < day]
    if len(a) < 30:
        return np.nan
    prev = a[a.index < day.replace(day=1)]
    return float(a.iloc[-1] / prev.iloc[-1] - 1) if len(prev) else np.nan


def pick(w, k):
    """每月倒數第 k 個有數據嘅平日（k=1＝月尾日，要喺最後 4 個曆日內）；k=0＝第 10 個交易日。"""
    out = {}
    for m, x in w.groupby(w.index.to_period("M")):
        if k == 0:
            if len(x) >= 15:
                out[m] = x.index[9]
        elif len(x) >= 15:
            d = x.index[-k]
            if k > 1 or (m.end_time.normalize() - d).days <= 3:
                out[m] = d
    return out


def run(hours, k=1, post=False):
    """回傳 DataFrame：index＝月份，欄＝貨幣對，值＝按訊號方向嘅視窗回報（未扣成本）；同埋訊號表。"""
    spx = PM.series("^GSPC"); R, S = {}, {}
    for s, (ix, sg, _) in PAIRS.items():
        w = sg * FX.window(s, hours); px = PM.series(ix); r, sig = {}, {}
        ref = FX.window(s, MAIN) if post else w            # 定盤後視窗用返主視窗嘅日子
        for m, d in pick(ref, k).items():
            if d not in w.index:
                continue
            z = mtd(px, d) - mtd(spx, d)
            if np.isnan(z) or z == 0:
                continue
            r[m] = -np.sign(z) * w[d]; sig[m] = z
        R[s] = pd.Series(r); S[s] = pd.Series(sig)
    return pd.DataFrame(R), pd.DataFrame(S)


def main():
    bp = lambda x: f"{1e4 * x:+.2f} 點子"  # noqa: E731
    R, S = run(MAIN); P = R.mean(axis=1).dropna(); P15 = P[P.index >= "2015-01"]; npos = int((R.mean() > 0).sum())
    ok = P.mean() > 0 and ts(P) >= 2.5 and P15.mean() > 0 and P15.mean() >= P.mean() / 2 and npos >= 5
    v = "✅ 支持" if ok else ("❌ 證偽" if P.mean() <= 0 else "未能判斷")
    out = ["# #1579–#1581：假設 H21 月尾定盤前對沖盤（倫敦 12:00–16:00）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；Yahoo 指數日線；訊號＝外國指數當月回報 − 標普 500；訊號 > 0 做空外幣；1 點子＝0.01%；只讀研究", "",
           "## #1579 驗證", "", "| 貨幣對（指數） | 月數 | 每月視窗回報（t） | 2015 之前 | 2015 之後（t） | 最近 5 年 |", "|---|---|---|---|---|---|"]
    for c in R:
        x = R[c].dropna(); out.append(f"| {c}（{PAIRS[c][0]}） | {len(x)} | {bp(x.mean())}（t {ts(x):+.2f}） | {bp(x[x.index < '2015-01'].mean())} | {bp(x[x.index >= '2015-01'].mean())}（t {ts(x[x.index >= '2015-01']):+.2f}） | {bp(x[x.index >= '2021-11'].mean())} |")
    out += [f"| 七個等權 | {len(P)} | {bp(P.mean())}（t {ts(P):+.2f}） | {bp(P[P.index < '2015-01'].mean())}（t {ts(P[P.index < '2015-01']):+.2f}） | {bp(P15.mean())}（t {ts(P15):+.2f}） | {bp(P[P.index >= '2021-11'].mean())}（t {ts(P[P.index >= '2021-11']):+.2f}） |", "",
            f"- 各自為正 {npos}／7；判決：**{v}**", ""]
    N = pd.DataFrame({s: R[s] - PAIRS[s][2] for s in R}); Q = N.mean(axis=1).dropna(); Q10 = Q[Q.index >= "2016-11"]; Q5 = Q[Q.index >= "2021-11"]
    ok80 = Q.mean() > 0 and ts(Q) >= 2 and Q10.mean() > 0 and Q5.mean() > 0
    out += ["## #1580 扣成本", "", "| | 每月平均（t） | 年化 Sharpe | 最近 10 年 | 最近 5 年 | 每年合計 |", "|---|---|---|---|---|---|",
            f"| 未扣成本 | {bp(P.mean())}（t {ts(P):+.2f}） | {P.mean() / P.std() * np.sqrt(12):.2f} | {bp(P[P.index >= '2016-11'].mean())} | {bp(P[P.index >= '2021-11'].mean())} | {1200 * P.mean():+.3f}% |",
            f"| 扣成本 | {bp(Q.mean())}（t {ts(Q):+.2f}） | {Q.mean() / Q.std() * np.sqrt(12):.2f} | {bp(Q10.mean())} | {bp(Q5.mean())} | {1200 * Q.mean():+.3f}% |", "",
            f"- 判決：**{'✅ 合格' if ok80 else '❌ 唔合格'}**（每年合計＝七個貨幣對等權、冇槓桿）", "", "## #1581 對照同描述（唔入判決）", "", "| 對照 | 每月平均（t） | 2015 之後（t） |", "|---|---|---|"]

    def row(lab, X):
        p = X.mean(axis=1).dropna(); out.append(f"| {lab} | {bp(p.mean())}（t {ts(p):+.2f}） | {bp(p[p.index >= '2015-01'].mean())}（t {ts(p[p.index >= '2015-01']):+.2f}） |")
    row("(a) 月尾前第 2 個交易日", run(MAIN, 2)[0]); row("(a) 月尾前第 3 個交易日", run(MAIN, 3)[0]); row("(a) 月中第 10 個交易日", run(MAIN, 0)[0])
    row("(b) 月尾日 08–16 點", run(tuple(range(8, 16)))[0]); row("(c) 月尾日定盤後 16–20 點（同方向；負數＝反彈）", run((16, 17, 18, 19), post=True)[0])
    big = S.abs().ge(S.abs().stack().quantile(2 / 3)); row("(d) 只做訊號絕對值最大三分一", R.where(big))
    row("(d) 其餘三分二", R.where(~big))
    out += ["", "- (e) 逐年（七個等權，未扣成本，點子／月）：" + "、".join(f"{y} {1e4 * x.mean():+.1f}" for y, x in P.groupby(P.index.year)), f"- 為正年份：{sum(x.mean() > 0 for _, x in P.groupby(P.index.year))}／{P.index.year.nunique()}；為正月份 {100 * (P > 0).mean():.0f}%", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
