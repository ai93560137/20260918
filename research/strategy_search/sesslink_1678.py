"""[IDEAS #1678] 假設 H91：「上一個時段 → 下一個時段」順勢／反轉機械式掃描。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/sesslink_1678.py → SESSLINK_1678.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "SESSLINK_1678.md")
SESS = {"亞洲": (0, 7), "歐洲": (7, 13), "美國": (13, 20)}
LINKS = (("亞洲", "歐洲", 0), ("歐洲", "美國", 0), ("美國", "亞洲", 1))


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 100 and x.std() > 0 else 0.0


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    rows = []; allrows = []
    for sym, (cost, split) in SC.A.items():
        s = SC.load(sym); s = s[s.index <= "2026-10-31 23:00"]; lon = s.index.tz_convert("Europe/London"); df = pd.DataFrame({"r": s.values, "h": lon.hour, "d": lon.normalize().tz_localize(None)}); df = df[(df.d.dt.dayofweek < 5) & (df.r.abs() < 0.05)]
        S = {}
        for n, (a, b) in SESS.items():
            g = df[(df.h >= a) & (df.h < b)].groupby("d").r; x = g.sum()[g.count() >= (b - a) - 1]; S[n] = x
        sp = pd.Timestamp(split)
        for a, b, lag in LINKS:
            x, y = S[a], S[b]
            if lag:
                days = y.index; k = days.searchsorted(x.index, side="right"); ok = k < len(days); J = pd.DataFrame({"x": x.values[ok], "y": y.values[k[ok]]}, index=days[k[ok]]); J = J[(J.index - x.index[ok]).days <= 4]
            else:
                J = pd.concat([x.rename("x"), y.rename("y")], axis=1).dropna()
            z = (np.sign(J.x) * J.y)[J.x != 0]; d1, d2, d3 = z[z.index < sp], z[z.index >= sp], z[z.index >= "2023-11-01"]; t1 = ts(d1); sg = np.sign(d1.mean()); n2 = sg * d2 - cost
            val = abs(t1) >= 3.5 and ts(sg * d2) >= 2.5 and sg * d2.mean() >= 0.75 * abs(d1.mean()) and sg * d3.mean() > 0; mon = val and n2.mean() > 0 and ts(n2) >= 2
            rec = (sym, f"{a} → {'翌日' if lag else ''}{b}", "順勢" if sg > 0 else "反轉", d1.mean(), t1, d2.mean(), ts(d2), d3.mean(), n2.mean(), ts(n2), val, mon); allrows.append(rec)
            if abs(t1) >= 3.5:
                rows.append(rec)
    out = ["# #1678：假設 H91「上一個時段 → 下一個時段」機械式掃描", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；倫敦時間：亞洲 0–7、歐洲 7–13、美國 13–20；統計量＝sign(上一時段)×下一時段；共 {len(allrows)} 格；發現 |t| ≥ 3.5；單位：點子；只讀研究", "",
           "| 品種 | 接力 | 方向 | 前半每次（t） | 後半每次（t） | 最近 3 年 | 後半扣成本（t） | 驗證 | 賺錢 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: -abs(r[4])):
        out.append(f"| {r[0]} | {r[1]} | {r[2]} | {bp(r[3])}（{r[4]:+.2f}） | {bp(r[5])}（{r[6]:+.2f}） | {bp(r[7])} | {bp(r[8])}（{r[9]:+.2f}） | {'✅' if r[10] else '❌'} | {'✅' if r[11] else '❌'} |")
    out += ["", f"- 發現 {len(rows)} 格；驗證通過 {sum(r[10] for r in rows)} 格；賺錢 {sum(r[11] for r in rows)} 格", f"- 判決：**{'✅ 有發現（只出影子提案）' if any(r[11] for r in rows) else '❌ 冇發現'}**",
            "- 全部 42 格前半 t 值最大嘅十格（描述）：" + "；".join(f"{r[0]} {r[1]} {r[4]:+.1f}→後半 {r[6]:+.1f}" for r in sorted(allrows, key=lambda r: -abs(r[4]))[:10]), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
