"""[IDEAS #1656] 假設 H69：每月期權到期週同之後一週。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/opex_1656.py → OPEX_1656.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "OPEX_1656.md")
COST = 0.0004


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def weeks(tk):
    s = PM.series(tk); r = s.pct_change().dropna(); r = r[(r.index >= "1990-01-01") & (r.index <= "2026-10-31")]; idx = r.index; rows = []
    for p in pd.period_range("1990-01", "2026-09", freq="M"):
        d = pd.Timestamp(p.start_time); fri = d + pd.Timedelta(days=(4 - d.dayofweek) % 7 + 14); k = idx.searchsorted(fri, side="right") - 1
        if k < 5 or k + 5 >= len(idx) or (fri - idx[k]).days > 1:
            continue
        rows.append((idx[k], float(r.iloc[k - 4:k + 1].sum()), float(r.iloc[k + 1:k + 6].sum()), float(r.iloc[k - 9:k - 4].sum()) if k >= 9 else np.nan))
    return pd.DataFrame(rows, columns=["d", "opex", "post", "pre"]).set_index("d"), r


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    out = ["# #1656：假設 H69 每月期權到期週同之後一週", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線 1990–2026-10；到期日＝第三個星期五（休市提前一日）；X＝到期週 − 之後一週；只讀研究", "",
           "| 指數 | 期間 | 月數 | 到期週（t） | 之後一週（t） | 普通 5 日平均 | X（t） | 扣成本（t） |", "|---|---|---|---|---|---|---|---|"]
    V = {}
    for n, tk in (("標普 500", "^GSPC"), ("納指 100", "^NDX")):
        W, r = weeks(tk); W["x"] = W.opex - W.post; V[n] = W
        for lab, lo, hi in (("1990–2026", "1990", "2027"), ("1990–2018", "1990", "2019"), ("2019–2026", "2019", "2027"), ("2022–2026", "2022", "2027")):
            q = W[(W.index >= lo) & (W.index < hi)]; rr = r[(r.index >= lo) & (r.index < hi)]
            out.append(f"| {n} | {lab} | {len(q)} | {pc(q.opex.mean())}（{ts(q.opex):+.2f}） | {pc(q.post.mean())}（{ts(q.post):+.2f}） | {pc(5 * rr.mean())} | {pc(q.x.mean())}（{ts(q.x):+.2f}） | {pc(q.x.mean() - COST)}（{ts(q.x - COST):+.2f}） |")
    W = V["標普 500"]; a, b = W[W.index < "2019"].x, W[W.index >= "2019"].x; sup = W.x.mean() > 0 and ts(W.x) >= 3 and a.mean() > 0 and b.mean() > 0; strg = b.mean() >= a.mean(); mon = sup and (b - COST).mean() > 0 and ts(b - COST) >= 2
    out += ["", f"- 支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if (sup and mon) else ('❌ 證偽' if W.x.mean() <= 0 else '❌ 冇發現')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
