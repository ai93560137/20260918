"""[IDEAS #11025] 假設 R26（診斷）：7 本黃金趨勢真倉用緊嘅規則，扣除金價本身升跌之後仲有冇額外價值。
規格同門檻以 IDEAS 預先登記為準（11-17 01:25 UTC），只測一次。只讀研究，唔改任何服務。
用法：python3 research/strategy_search/goldalpha_11025.py → GOLDALPHA_11025.md"""
import datetime as dt
import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.argv = sys.argv[:1]
import numpy as np      # noqa: E402
import pandas as pd     # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asia_sweep as A           # noqa: E402
import frame_1272 as F           # noqa: E402
import h4wide_1402 as H          # noqa: E402
import hkctrl_1661 as HC         # noqa: E402  Newey-West
import momo_strict_1164 as M3    # noqa: E402
import momo_strict_1178 as M5    # noqa: E402
import trend_strict_1128 as T    # noqa: E402

OUT = os.path.join(HERE, "GOLDALPHA_11025.md")


def q_series(tr, ri=2):
    ts = pd.to_datetime([q[0] for q in tr], unit="s"); r = pd.Series([q[ri] for q in tr], index=ts)
    return r.groupby(r.index.to_period("Q")).sum()


def strict(fn):
    tr = []
    for src, a, b in (("duka", "2010-01-01", "2014-12-31"), ("duka", "2015-01-01", "2022-12-31"), ("mt5", "2023-01-01", "2026-10-30")):
        tr += list(fn(A.load(src, a, b)))
    return q_series(tr)


def reg(y, g):
    m = pd.concat([y, g], axis=1).dropna(); X = np.column_stack([np.ones(len(m)), m.iloc[:, 1].values])
    b, t = HC.nw(X, m.iloc[:, 0].values, lag=2)
    dn = m.iloc[:, 0][m.iloc[:, 1] < 0]; up = m.iloc[:, 0][m.iloc[:, 1] >= 0]
    return {"n": len(m), "a": b[0], "ta": t[0], "b": b[1], "tb": t[1], "dn": dn.mean(), "ndn": len(dn), "up": up.mean(), "mean": m.iloc[:, 0].mean()}


def main():
    # 金價季度回報（日線 1975–2026）
    restore = F.OG.patch("gold"); gd = F.RB.load(); cx = F.M3.d1ctx(gd)
    try:
        fr = {r[0]: r for r in [F.BASE] + F.RULES}
        daily = {"942 #1268 基準": q_series(F.simulate(cx, fr["#1268e"])), "926 #1300 方向反轉出場": q_series(F.simulate(cx, fr["#1300"])),
                 "940 #1285 單日急升入場": q_series(F.simulate(cx, fr["#1285"]))}
    finally:
        try:
            restore()
        except Exception:  # noqa: BLE001
            pass
    px = pd.Series(gd["c"], index=pd.to_datetime(gd["t"], unit="s")); g = px.resample("QE").last().pct_change().dropna(); g.index = g.index.to_period("Q")
    tr1114 = [e for e in T.RULES if e[0] == "#1114"][0][2]
    H.NRAND = 0; _, _, tr1421, _ = H.work(("MACD", 3))
    m1 = {"933 #1114 月頭三日區間突破": strict(tr1114), "937 #1165 日線急動＋SMA50": strict(M3.r1165), "939 #1178 Keltner 突破": strict(M5.r1178),
          "944 #1421 H4 MACD": q_series(tr1421, 3)}
    Q = pd.period_range("2010Q1", "2026Q3", freq="Q"); allr = {**m1, **daily}
    Z = pd.DataFrame({k: v.reindex(Q).fillna(0.0) for k, v in allr.items()}); port = (Z / Z.std(ddof=1)).mean(axis=1)
    gq = g.reindex(Q)
    P = reg(port, gq)
    has = P["a"] > 0 and P["ta"] >= 2.0 and P["dn"] >= 0
    only = P["ta"] < 2.0 and P["dn"] < 0
    verdict = "有擇時價值（alpha 顯著而且金價跌嘅季度唔蝕）" if has else ("主要係揸金（alpha 唔顯著而且金價跌嘅季度蝕）" if only else "介乎兩者之間")
    f = lambda v: f"{v:+.3f}"  # noqa: E731
    out = ["# #11025：黃金趨勢真倉規則——扣除金價本身之後仲有冇額外價值（診斷）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；每條規則按入場日歸季、季度 R 合計；金價季度回報 g；迴歸 R_季＝alpha＋β×g（Newey-West 2 期）；只讀研究，只測一次，唔出交易提案", "",
           "## 主檢驗：七條等權組合，2010Q1–2026Q3", "",
           "| 季數 | 季度平均（標準化） | alpha（t） | β（t） | 金價升嘅季度平均 | 金價跌嘅季度平均（季數） |", "|---|---|---|---|---|---|",
           f"| {P['n']} | {f(P['mean'])} | {f(P['a'])}（{P['ta']:+.2f}） | {P['b']:+.2f}（{P['tb']:+.2f}） | {f(P['up'])} | {f(P['dn'])}（{P['ndn']}） |", "",
           f"- **判定：{verdict}**", "",
           "## 每條規則，2010Q1–2026Q3（單位：R／季）", "", "| 真倉／規則 | 季度平均 | alpha（t） | β（每 1% 金價，t） | 金價升嘅季度 | 金價跌嘅季度 |", "|---|---|---|---|---|---|"]
    for k in allr:
        s = reg(Z[k], gq); out.append(f"| {k} | {f(s['mean'])} | {f(s['a'])}（{s['ta']:+.2f}） | {s['b'] / 100:+.3f}（{s['tb']:+.2f}） | {f(s['up'])} | {f(s['dn'])} |")
    out += ["", "## 日線三條，1975Q2–2026Q3（包 1980–2000 長熊；單位：R／季）", "", "| 規則 | 季數 | 季度平均 | alpha（t） | β（每 1% 金價，t） | 金價升嘅季度 | 金價跌嘅季度（季數） |", "|---|---|---|---|---|---|---|"]
    QL = pd.period_range("1975Q2", "2026Q3", freq="Q")
    for k, v in daily.items():
        s = reg(v.reindex(QL).fillna(0.0), g.reindex(QL)); out.append(f"| {k} | {s['n']} | {f(s['mean'])} | {f(s['a'])}（{s['ta']:+.2f}） | {s['b'] / 100:+.3f}（{s['tb']:+.2f}） | {f(s['up'])} | {f(s['dn'])}（{s['ndn']}） |")
    out += ["", "- 註：按入場日歸季，跨季持倉嘅單會同金價季度回報有少少錯位；規則可以做空，所以金價跌唔一定蝕。", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
