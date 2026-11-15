"""[IDEAS #1677] 假設 H90：內地休市日，東南亞股市有冇同樣偏強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/asean_1677.py → ASEAN_1677.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as C     # noqa: E402
import hkreopen_1658 as HR  # noqa: E402
import premia_1453 as PM    # noqa: E402

OUT = os.path.join(HERE, "ASEAN_1677.md")
AS = {"馬來西亞": "%5EKLSE", "印尼": "%5EJKSE", "泰國": "%5ESET.BK", "菲律賓": "PSEI.PS"}
CT = {"印度": "%5EBSESN", "紐西蘭": "%5ENZ50"}


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def rets(tk):
    c = HR.yahoo_ohlcv(tk).c; r = c.pct_change().dropna(); return r[(r.index >= "2000-01-01") & (r.index <= "2026-10-31") & (r.index.dayofweek < 5) & (r.abs() < 0.15) & (r != 0)]


def ctrl(r, sh):
    df = pd.DataFrame({"r": r}); df["c"] = (~df.index.isin(sh.index)).astype(float); m = df.index.to_period("M"); k = df.groupby(m).cumcount(); kr = df.iloc[::-1].groupby(m[::-1]).cumcount()[::-1]; df["tom"] = ((k < 3) | (kr == 0)).astype(float)
    X = np.column_stack([np.ones(len(df)), df.c.values, df.tom.values] + [(df.index.dayofweek == d).astype(float) for d in range(4)]); b, t = C.nw(X, df.r.values); return b[1], t[1]


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    sh = PM.series("000001.SS"); out = ["# #1677：假設 H90 內地休市日，東南亞股市", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；休市日＝上證冇開市而當地有成交嘅平日；控制＝當地月頭窗口＋星期幾，Newey-West t；只讀研究", "",
                                        "| 指數 | 期間 | 休市日數 | 休市日（t） | 其他日子 | 差距（Welch t） | 2000–2012 差距 | 2013–2026 差距 | 控制後系數（t） |", "|---|---|---|---|---|---|---|---|---|"]
    R, res = {}, {}
    for grp in (AS, CT):
        for n, tk in grp.items():
            try:
                r = rets(tk)
            except Exception as exc:  # noqa: BLE001
                out.append(f"| {n} | 冇數據 {str(exc)[:50]} | | | | | | | |"); continue
            R[n] = r
    P = pd.DataFrame({n: R[n] for n in AS if n in R}).mean(axis=1).dropna(); R["**東南亞四國等權**"] = P
    for n, r in R.items():
        c = pd.Series(~r.index.isin(sh.index), index=r.index); a, b = r[c], r[~c]; d = []
        for lo, hi in (("2000", "2013"), ("2013", "2027")):
            m = (r.index >= lo) & (r.index < hi); d.append(r[m & c].mean() - r[m & ~c].mean() if (m & c).sum() > 10 else np.nan)
        cb, ct = ctrl(r, sh); res[n] = (a.mean() - b.mean(), welch(a, b), d, ct)
        out.append(f"| {n} | {r.index[0]:%Y-%m}–{r.index[-1]:%Y-%m} | {len(a)} | {pc(a.mean())}（{C.ts(a):+.2f}） | {pc(b.mean())} | {pc(a.mean() - b.mean())}（{welch(a, b):+.2f}） | {pc(d[0])} | {pc(d[1])} | {pc(cb)}（{ct:+.2f}） |")
    p = res["**東南亞四國等權**"]; npos = sum(res[n][0] > 0 for n in AS if n in res); sup = p[1] >= 3 and npos >= 3 and p[2][0] > 0 and p[2][1] > 0 and p[3] >= 2.5; clean = all(abs(res[n][1]) < 2 for n in CT if n in res); keep = p[2][1] >= 0.75 * p[2][0]
    out += ["", f"- 為正 {npos}／{len([n for n in AS if n in res])}；支持 {'✓' if sup else '✗'}；對照乾淨 {'✓' if clean else '✗'}；冇減弱 {'✓' if keep else '✗'}", f"- 判決：**{'✅ 支持（區內現象）' if sup else ('❌ 證偽' if p[0] <= 0 else '❌ 冇發現／未能判斷')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
