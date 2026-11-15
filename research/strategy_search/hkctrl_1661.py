"""[IDEAS #1661] 假設 H74：內地休市日港股偏強——扣除月頭效應、星期幾、香港假期前之後仲有冇。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/hkctrl_1661.py → HKCTRL_1661.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "HKCTRL_1661.md")


def nw(X, y, lag=5):
    b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b; Xe = X * e[:, None]; S = Xe.T @ Xe
    for k in range(1, lag + 1):
        G = Xe[k:].T @ Xe[:-k]; S += (1 - k / (lag + 1)) * (G + G.T)
    iX = np.linalg.inv(X.T @ X); V = iX @ S @ iX; return b, b / np.sqrt(np.diag(V))


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 and x.std() > 0 else float("nan")


def frame(tk):
    sh = PM.series("000001.SS"); h = PM.series(tk); h = h[(h.index >= "2000-01-01") & (h.index <= "2026-10-31")]; r = h.pct_change().dropna(); df = pd.DataFrame({"r": r})
    df["c"] = (~df.index.isin(sh.index)).astype(float); m = df.index.to_period("M"); k = df.groupby(m).cumcount(); kr = df.iloc[::-1].groupby(m[::-1]).cumcount()[::-1]; df["tom"] = ((k < 3) | (kr == 0)).astype(float)
    gap = pd.Series(df.index[1:] - df.index[:-1], index=df.index[:-1]).dt.days; wk = pd.Series(df.index.dayofweek, index=df.index); nxt = gap.reindex(df.index); df["preh"] = (((wk < 4) & (nxt > 1)) | ((wk == 4) & (nxt > 3))).astype(float)
    for d in range(4):
        df[f"w{d}"] = (wk == d).astype(float)
    df["yr"] = (df.index.year - 2013) / 10.0; return df


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1661：假設 H74 內地休市日港股偏強——扣除月頭效應、星期幾、香港假期前", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線 2000-01–2026-10；月頭窗口＝每月最後一個同頭三個交易日；Newey-West（5 期）t；只讀研究", ""]
    res = {}
    for n, tk in (("恒生指數", "^HSI"), ("國企指數", "^HSCE")):
        df = frame(tk); cols = ["c", "tom", "preh", "w0", "w1", "w2", "w3"]; X = np.column_stack([np.ones(len(df))] + [df[c].values for c in cols]); b, t = nw(X, df.r.values)
        X2 = np.column_stack([X, df.c.values * df.yr.values]); b2, t2 = nw(X2, df.r.values); c = df.c == 1; tm = df.tom == 1
        a1, a2, a3, a4 = df.r[c & ~tm], df.r[c & tm], df.r[~c & tm], df.r[~c & ~tm]
        rng = np.random.default_rng(1661); mon = df.index.month.values; obs = df.r[c].mean(); cnt = pd.Series(mon[c.values]).value_counts(); pools = {m_: df.r.values[mon == m_] for m_ in cnt.index}; sims = np.zeros(10000)
        for m_, k in cnt.items():
            sims += rng.choice(pools[m_], size=(10000, k)).sum(axis=1)
        sims /= cnt.sum(); p = float((sims >= obs).mean()); res[n] = (b[1], t[1])
        out += [f"## {n}", "", "| 變數 | 系數 | t |", "|---|---|---|", f"| **內地休市日** | **{pc(b[1])}** | **{t[1]:+.2f}** |", f"| 月頭窗口 | {pc(b[2])} | {t[2]:+.2f} |", f"| 香港假期前一日 | {pc(b[3])} | {t[3]:+.2f} |", "",
                f"- 冇控制變數：休市日 {pc(df.r[c].mean())}（{int(c.sum())} 日）", f"- (a) 唔喺月頭窗口嘅休市日：{pc(a1.mean())}（t {ts(a1):+.2f}，{len(a1)} 日）；唔喺月頭窗口嘅普通日 {pc(a4.mean())}",
                f"- (b) 喺月頭窗口嘅休市日：{pc(a2.mean())}（t {ts(a2):+.2f}，{len(a2)} 日）；喺月頭窗口嘅普通日 {pc(a3.mean())}（t {ts(a3):+.2f}，{len(a3)} 日）", f"- (c) 同月份隨機置換 10,000 次：p＝{p:.4f}", f"- (d) 休市日 × 年份趨勢：每十年 {pc(b2[-1])}（t {t2[-1]:+.2f}）", ""]
    b, t = res["恒生指數"]; v = "✅ 穩健" if (b >= 0.002 and t >= 2.5) else ("❌ 被月頭效應解釋" if (b < 0.0015 or t < 2) else "介乎兩者之間")
    out += [f"## 判決：**{v}**（恒指休市日系數 {pc(b)}，t {t:+.2f}）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
