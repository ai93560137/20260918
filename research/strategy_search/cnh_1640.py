"""[IDEAS #1640] 假設 H53：內地休市（冇人民幣中間價）嘅日子，離岸人民幣走勢——前半搵、後半驗。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/cnh_1640.py → CNH_1640.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "CNH_1640.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    s, _ = FX.load("USDCNH"); hk = s.index.tz_convert("Asia/Hong_Kong"); d = (hk - pd.Timedelta(hours=6)).normalize().tz_localize(None); r = pd.Series(s.values, index=d).groupby(level=0).sum(); r = r[(r.index.dayofweek < 5) & (r.abs() < 0.05) & (r.index <= "2026-10-31")]
    sh = PM.series("000001.SS"); c = pd.Series(~r.index.isin(sh.index), index=r.index); ro = c.shift(1).fillna(False) & ~c; dis, val = r[r.index < "2019-01-01"], r[r.index >= "2019-01-01"]; a = dis[c[dis.index]]
    out = ["# #1640：假設 H53 內地休市（冇中間價）嘅日子，離岸人民幣走勢", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy USDCNH 每小時買入價合成日回報（香港 06:00 分界）{r.index[0]:%Y-%m}–{r.index[-1]:%Y-%m}；正＝美元升／人民幣跌；單位：點子；只讀研究", "",
           f"- 發現期（–2018-12）：內地休市日 {len(a)} 日，平均 {bp(a.mean())}（t {ts(a):+.2f}）；其他日子 {bp(dis[~c[dis.index]].mean())}；重開第一日 {bp(dis[ro[dis.index]].mean())}（t {ts(dis[ro[dis.index]]):+.2f}）"]
    if abs(ts(a)) < 2.5:
        out += ["- 發現期 |t| < 2.5 → **按登記停喺呢度：冇規律**（冇跑驗證期）", ""]
    else:
        sg = np.sign(a.mean()); b = sg * val[c[val.index]]; n = b - 0.0003; ps = b.mean() > 0 and ts(b) >= 2 and b.mean() >= 0.75 * abs(a.mean())
        out += [f"- 驗證期（2019-01 起）：{len(b)} 日，按發現期方向 {bp(b.mean())}（t {ts(b):+.2f}）；扣 0.03%：{bp(n.mean())}（t {ts(n):+.2f}） → **{'✅ 通過' if ps else '❌ 唔通過'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
