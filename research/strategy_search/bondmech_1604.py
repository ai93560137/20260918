"""[IDEAS #1604–#1605] 月尾債券效應機制檢驗：指數基金出現之前（1962–1985）有冇；再融資月份係咪更強。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/bondmech_1604.py → BONDMECH_1604.md"""
import datetime as dt
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "BONDMECH_1604.md")
MD = os.path.join(HERE, "..", "macro_data")


def fred(i):
    d = pd.read_csv(os.path.join(MD, f"fred_{i}.csv")); d.columns = ["d", "v"]; s = pd.to_numeric(d.v, errors="coerce"); s.index = pd.to_datetime(d.d); s = s.dropna(); return s[s.index <= "2026-10-31"]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 10 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def windows(i):
    dy = fred(i).diff().dropna(); m = pd.Series(dy.index.to_period("M"), index=dy.index); rk = m.groupby(m).cumcount(ascending=False); sd = dy.rolling(60).std().shift(3)
    inw = rk <= 2; w = dy[inw].groupby(m[inw]).sum(); s = sd[rk == 2].groupby(m[rk == 2]).last(); z = (w / (s * np.sqrt(3))).dropna(); return w, z


def main():
    b = lambda x: f"{100 * x:+.2f} 基點"  # noqa: E731
    w, z = windows("DGS10"); P = lambda a, c: z[(z.index >= a) & (z.index <= c)]; old, new, mid = P("1962-01", "1985-12"), P("1990-01", "2026-10"), P("1986-01", "1989-12"); tw = welch(old, new)  # noqa: E731
    v = "支持指數機制（以前弱好多）" if (old.mean() >= new.mean() / 2 and tw >= 2) else ("唔支持（效應一直都有）" if old.mean() <= new.mean() / 2 else "未能判斷")
    out = ["# #1604–#1605：月尾債券效應機制檢驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED DGS10 由 {w.index[0]}；z＝最後 3 日孳息變動 ÷（之前 60 日日變動標準差 × √3）；只讀研究", "",
           "## #1604 指數基金出現之前", "", "| 期間 | 月數 | z 平均（t） | 原始變動平均（t） |", "|---|---|---|---|"]
    for lab, a, c in (("1962–1985（未睇過）", "1962-01", "1985-12"), ("1986–1989", "1986-01", "1989-12"), ("1990–2026", "1990-01", "2026-10")):
        x, r = P(a, c), w[(w.index >= a) & (w.index <= c)]; out.append(f"| {lab} | {len(x)} | {x.mean():+.3f}（t {ts(x):+.2f}） | {b(r.mean())}（t {ts(r):+.2f}） |")
    out += ["", f"- 1962–1985 對 1990–2026：Welch t {tw:+.2f}；判決：**{v}**", "- 逐十年 z 平均：" + "、".join(f"{y}s {x.mean():+.3f}（t {ts(x):+.1f}）" for y, x in z.groupby((z.index.year // 10) * 10)), ""]
    out += ["## #1605 再融資月份（2、5、8、11 月尾）", "", "| 年期 | 再融資月份（t） | 其他月份（t） | 差距 Welch t | 季尾月 3／6／9／12 | 12 月 |", "|---|---|---|---|---|---|"]
    res = {}
    for i in ("DGS5", "DGS10", "DGS30"):
        w_, _ = windows(i); w_ = w_[w_.index >= "1990-01"]; a, c = w_[w_.index.month.isin((2, 5, 8, 11))], w_[~w_.index.month.isin((2, 5, 8, 11))]; res[i] = (a.mean() - c.mean(), welch(a, c))
        out.append(f"| {i[3:]} 年 | {b(a.mean())}（t {ts(a):+.2f}） | {b(c.mean())}（t {ts(c):+.2f}） | {welch(a, c):+.2f} | {b(w_[w_.index.month.isin((3, 6, 9, 12))].mean())} | {b(w_[w_.index.month == 12].mean())} |")
    d, t = res["DGS10"]; out += ["", f"- 判決（10 年期）：**{'支持' if (d < 0 and t <= -2) else ('唔支持' if d >= 0 else '未能判斷')}**", "- 10 年期逐月（最後 3 日，基點）：" + "、".join(f"{k} 月 {100 * x.mean():+.1f}" for k, x in windows('DGS10')[0].loc['1990-01':].groupby(windows('DGS10')[0].loc['1990-01':].index.month)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
