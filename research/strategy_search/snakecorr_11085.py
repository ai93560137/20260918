"""[IDEAS #11085] 診斷：#11084 黃金 3 日通道反手同 7 條黃金真倉規則等權組合嘅相關性同加入後效果。條件由天覆陣定，預先登記（11-17 18:34 UTC），只計一次。
用法：python3 research/strategy_search/snakecorr_11085.py → SNAKECORR_11085.md"""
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
import momo_strict_1164 as M3    # noqa: E402
import momo_strict_1178 as M5    # noqa: E402
import snakegold_11084 as SG     # noqa: E402
import trend_strict_1128 as T    # noqa: E402

OUT = os.path.join(HERE, "SNAKECORR_11085.md")
SETS = (("duka", "2010-01-01", "2014-12-31"), ("duka", "2015-01-01", "2022-12-31"), ("mt5", "2023-01-01", "2026-10-30"))


def m_series(tr, ri=2):
    ts = pd.to_datetime([q[0] for q in tr], unit="s"); r = pd.Series([q[ri] for q in tr], index=ts); return r.groupby(r.index.to_period("M")).sum()


def strict(fn):
    tr = []
    for src, a, b in SETS:
        tr += list(fn(A.load(src, a, b)))
    return m_series(tr)


def stats(x):
    eq = x.cumsum(); dd = float((eq - eq.cummax()).min()); return float(x.mean() / x.std(ddof=1) * np.sqrt(12)), dd


def main():
    restore = F.OG.patch("gold"); gd = F.RB.load(); cx = F.M3.d1ctx(gd)
    try:
        fr = {r[0]: r for r in [F.BASE] + F.RULES}
        legs = {"#1268": m_series(F.simulate(cx, fr["#1268e"])), "#1300": m_series(F.simulate(cx, fr["#1300"])), "#1285": m_series(F.simulate(cx, fr["#1285"]))}
    finally:
        try:
            restore()
        except Exception:  # noqa: BLE001
            pass
    tr1114 = [e for e in T.RULES if e[0] == "#1114"][0][2]; H.NRAND = 0; _, _, tr1421, _ = H.work(("MACD", 3))
    legs.update({"#1114": strict(tr1114), "#1165": strict(M3.r1165), "#1178": strict(M5.r1178), "#1421": m_series(tr1421, 3)})
    ds = [A.load("duka", "2010-01-01", "2022-12-31"), A.load("mt5", "2023-01-01", "2026-10-30")]
    t, o, h, l, c = (np.concatenate([np.asarray(d[k]) for d in ds]) for k in ("t", "o", "h", "l", "c")); X = SG.sim(t.astype(np.int64), o, h, l, c, 3, 0.50)
    snake = X.groupby(X.index.to_period("M")).sum()
    M = pd.period_range("2010-01", "2026-10", freq="M"); Z = pd.DataFrame({k: v.reindex(M).fillna(0.0) for k, v in legs.items()}); Z = Z / Z.std(ddof=1)
    s = snake.reindex(M).fillna(0.0); s = s / s.std(ddof=1)
    p7 = Z.mean(axis=1); p8 = pd.concat([Z, s.rename("#11084")], axis=1).mean(axis=1)
    rho = float(np.corrcoef(s, p7)[0, 1]); sh7, dd7 = stats(p7); sh8, dd8 = stats(p8)
    c1 = rho < 0.5; c2 = sh8 > sh7; c3 = dd8 >= dd7; ok = c1 and c2 and c3
    out = ["# #11085：診斷——#11084 黃金 3 日通道反手同 7 條黃金真倉規則", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；月度 R（按入場月份），每條除以自己標準差；2010-01–2026-10（{len(M)} 個月）；條件由天覆陣定；只讀研究", "",
           f"- #11084 同 7 條等權組合月度相關：**{rho:+.2f}**（要 < 0.5）",
           f"- 7 條組合：年化 Sharpe {sh7:.2f}、最大回落 {dd7:.2f}（標準化單位）；8 條（加入 #11084）：Sharpe {sh8:.2f}、最大回落 {dd8:.2f}", "",
           "| 真倉規則 | 同 #11084 月度相關 |", "|---|---|"] + [f"| {k} | {np.corrcoef(s, Z[k])[0, 1]:+.2f} |" for k in Z.columns] + ["",
           f"- (1) 相關 < 0.5：{'✓' if c1 else '✗'}；(2) Sharpe 改善：{'✓' if c2 else '✗'}；(3) 最大回落唔差過：{'✓' if c3 else '✗'}", "",
           f"## 判決：**{'✅ 過天覆陣條件（可考慮影子板留底）' if ok else '❌ 唔過天覆陣條件'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
