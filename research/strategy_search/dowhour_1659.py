"""[IDEAS #1659] 假設 H72：「星期幾 × 鐘數」機械式掃描。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/dowhour_1659.py → DOWHOUR_1659.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "DOWHOUR_1659.md")
DOW = "一二三四五"


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 60 and x.std() > 0 else 0.0


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    rows, ncell = [], 0
    for sym, (cost, split) in SC.A.items():
        s = SC.load(sym); s = s[s.index <= "2026-10-31 23:00"]; lon = s.index.tz_convert("Europe/London"); df = pd.DataFrame({"r": s.values, "h": lon.hour, "w": lon.dayofweek, "d": lon.normalize().tz_localize(None)})
        df = df[(df.w < 5) & (df.h < 20) & (df.r.abs() < 0.05)]; sp = pd.Timestamp(split)
        tall = {h: (ts(g[g.d < sp].r)) for h, g in df.groupby("h")}
        for (w, h), g in df.groupby(["w", "h"]):
            ncell += 1; a, b = g[g.d < sp].r, g[g.d >= sp].r; ta = ts(a)
            if abs(ta) < 4.0:
                continue
            sg = np.sign(a.mean()); b3 = g[g.d >= "2023-11-01"].r; same = all(np.sign(df[(df.w == k) & (df.h == h) & (df.d < sp)].r.mean()) == sg for k in range(5))
            val = ts(sg * b) >= 2.5 and sg * b.mean() >= 0.75 * abs(a.mean()) and sg * b3.mean() > 0; n = sg * b - cost; mon = val and n.mean() > 0 and ts(n) >= 2
            rows.append((sym, w, h, sg, a.mean(), ta, b.mean(), ts(b), b3.mean(), n.mean(), ts(n), val, mon, same, tall[h]))
    out = ["# #1659：假設 H72「星期幾 × 鐘數」機械式掃描", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；倫敦時間 0–19 點；共 {ncell} 格；發現 |t| ≥ 4.0；驗證 t ≥ 2.5＋後半 ≥ 前半 75%＋最近 3 年同號；單位：點子（0.01%）；只讀研究", "",
           "| 品種 | 星期 | 倫敦鐘數 | 方向 | 前半每次（t） | 後半每次（t） | 最近 3 年 | 後半扣成本（t） | 驗證 | 賺錢 | 五日同向（＝已知鐘數規律） |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: -abs(r[5])):
        out.append(f"| {r[0]} | {DOW[r[1]]} | {r[2]}–{r[2] + 1} | {'多' if r[3] > 0 else '空'} | {bp(r[4])}（{r[5]:+.2f}） | {bp(r[6])}（{r[7]:+.2f}） | {bp(r[8])} | {bp(r[9])}（{r[10]:+.2f}） | {'✅' if r[11] else '❌'} | {'✅' if r[12] else '❌'} | {'係（全鐘 t ' + format(r[14], '+.1f') + '）' if r[13] else '唔係'} |")
    nv = sum(r[11] for r in rows); nm = sum(r[12] for r in rows); new = [r for r in rows if r[12] and not r[13]]
    out += ["", f"- 發現 {len(rows)} 格；驗證通過 {nv} 格；賺錢 {nm} 格；其中唔係已知鐘數規律嘅 {len(new)} 格", f"- 判決：**{'✅ 有發現（只出影子提案）' if new else '❌ 冇新發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
