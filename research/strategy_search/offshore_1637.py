"""[IDEAS #1637] 假設 H51：內地休市期間，境外中國資產偏升——A50 CFD、美國上市 A 股 ETF（ASHR）、恒指 1997–1999。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/offshore_1637.py → OFFSHORE_1637.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "OFFSHORE_1637.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def a50():
    s, _ = FX.load("CHIIDXUSD"); hk = s.index.tz_convert("Asia/Hong_Kong"); d = (hk - pd.Timedelta(hours=6)).normalize().tz_localize(None)      # 夜盤（香港凌晨）歸前一個交易日之後：以香港 06:00 做分界
    r = pd.Series(s.values, index=d).groupby(level=0).sum(); return r[(r.index.dayofweek < 5) & (r.abs() < 0.15)]


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh = PM.series("000001.SS"); S = {"(a) 富時中國 A50 CFD（新加坡）": a50(), "(b) ASHR（美國上市 A 股 ETF）": PM.series("ASHR").pct_change().dropna(), "(c) 恒生指數 1997-07–1999-12": PM.series("^HSI").pct_change().dropna().loc["1997-07-10":"1999-12-31"]}
    out = ["# #1637：假設 H51 內地休市期間，境外中國資產偏升（未睇過嘅工具同年份）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；休市日＝上證冇開市嘅平日（該工具有開市）；只讀研究", "",
           "| 序列 | 期間 | 休市日數 | 休市日平均（t） | 其他日子 | 差距（Welch t） | 為正 | 重開第一日（t） |", "|---|---|---|---|---|---|---|---|"]
    R = {}
    for nm, r in S.items():
        r = r[(r.index >= sh.index[0]) & (r.index <= "2026-10-31")]; c = pd.Series(~r.index.isin(sh.index), index=r.index); ro = c.shift(1).fillna(False) & ~c; a, b = r[c], r[~c]; R[nm] = (a.mean(), welch(a, b) if len(a) > 5 else float("nan"))
        out.append(f"| {nm} | {r.index[0]:%Y-%m}–{r.index[-1]:%Y-%m} | {len(a)} | {pc(a.mean())}（{ts(a):+.2f}） | {pc(b.mean())} | {pc(a.mean() - b.mean())}（{R[nm][1]:+.2f}） | {100 * (a > 0).mean():.0f}% | {pc(r[ro].mean())}（{ts(r[ro]):+.2f}） |")
    k = list(R); ma, ta = R[k[0]]; mb, tb = R[k[1]]; mc, _ = R[k[2]]
    v = "✅ 支持" if (ma > 0 and mb > 0 and max(ta, tb) >= 2 and mc > 0) else ("❌ 證偽" if (ma <= 0 and mb <= 0) else "未能判斷")
    out += ["", f"- 判決：**{v}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
