"""[IDEAS #1598] 假設 H30：月尾最後 3 個交易日美債孳息偏跌（債券指數延長存續期買盤）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/bondext_1598.py → BONDEXT_1598.md"""
import datetime as dt
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "BONDEXT_1598.md")
MD = os.path.join(HERE, "..", "macro_data")
DUR = {"DGS5": 4.6, "DGS10": 8.5, "DGS30": 18.0}


def fred(i):
    d = pd.read_csv(os.path.join(MD, f"fred_{i}.csv")); d.columns = ["d", "v"]; s = pd.to_numeric(d.v, errors="coerce"); s.index = pd.to_datetime(d.d); s = s.dropna(); return s[(s.index >= "1989-12-01") & (s.index <= "2026-10-31")]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def parts(i):
    y = fred(i); dy = y.diff().dropna(); dy = dy[dy.index >= "1990-01-01"]; m = pd.Series(dy.index.to_period("M"), index=dy.index); rk = m.groupby(m).cumcount(ascending=False)   # 0＝月尾日
    inw = rk <= 2; win = dy[inw].groupby(m[inw]).sum(); return dy, inw, win[win.index <= "2026-10"]


def main():
    b = lambda x: f"{100 * x:+.2f} 基點"  # noqa: E731
    out = ["# #1598：假設 H30 月尾最後 3 個交易日美債孳息偏跌", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED 定期限孳息日線 1990-01–2026-10；1 基點＝0.01 個百分點；只讀研究", "",
           "| 年期 | 窗口 3 日合計變動（t） | 1990–2008 | 2009–2026 | 最近 10 年（t） | 窗口日均 − 其他日均（Welch t） |", "|---|---|---|---|---|---|"]
    R = {}
    for i in DUR:
        dy, inw, w = parts(i); w1, w2, w10 = w[w.index < "2009-01"], w[w.index >= "2009-01"], w[w.index >= "2016-11"]; tw = welch(dy[inw], dy[~inw]); R[i] = (w, w1, w2, w10, tw)
        out.append(f"| {i[3:]} 年 | {b(w.mean())}（t {ts(w):+.2f}） | {b(w1.mean())}（t {ts(w1):+.2f}） | {b(w2.mean())}（t {ts(w2):+.2f}） | {b(w10.mean())}（t {ts(w10):+.2f}） | {b(dy[inw].mean() - dy[~inw].mean())}（t {tw:+.2f}） |")
    w, w1, w2, w10, tw = R["DGS10"]; ok = w.mean() < 0 and ts(w) <= -2.5 and w1.mean() < 0 and w2.mean() < 0 and w10.mean() <= w.mean() / 2 and tw <= -2 and all(R[i][0].mean() < 0 for i in DUR)
    v = "✅ 支持" if ok else ("❌ 證偽" if w.mean() >= 0 else "未能判斷"); p = -DUR["DGS10"] * w / 100 - 0.0002; p5 = p[p.index >= "2021-11"]
    out += ["", f"- 判決：**{v}**", "", "## 賺錢（10 年期，描述性換算：價格回報 ≈ −8.5 × 孳息變動，扣 0.02%／次）", "",
            f"- 每月 {100 * p.mean():+.3f}%（t {ts(p):+.2f}）；年化 Sharpe {p.mean() / p.std() * np.sqrt(12):.2f}；2009 之後 {100 * p[p.index >= '2009-01'].mean():+.3f}%（t {ts(p[p.index >= '2009-01']):+.2f}）；最近 5 年 {100 * p5.mean():+.3f}%（t {ts(p5):+.2f}）；每年合計 {1200 * p.mean():+.2f}%",
            f"- 判決：**{'✅ 合格（要確認券商有冇美債 CFD）' if (v.startswith('✅') and p.mean() > 0 and ts(p) >= 2 and p5.mean() > 0) else '❌ 唔合格'}**",
            "- 10 年期逐五年（窗口合計，基點）：" + "、".join(f"{y}–{y + 4} {100 * x.mean():+.2f}" for y, x in w.groupby((w.index.year // 5) * 5)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
