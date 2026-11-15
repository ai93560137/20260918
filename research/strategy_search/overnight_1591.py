"""[IDEAS #1591–#1592] 假設 H25：標普大跌日之後，紐約凌晨 01:00–04:00（歐洲開市）做多有正回報。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/overnight_1591.py → OVERNIGHT_1591.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eurcheck_1590 as EC  # noqa: E402
import fixusd_1571 as FX  # noqa: E402
import localfix_1587 as LF  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "OVERNIGHT_1591.md")
COST = 0.00012


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def prev_ret(w, tk):
    """每個視窗日 d：d 之前最後一個指數日線收市對收市回報。"""
    r = PM.series(tk).pct_change().dropna(); idx = r.index.searchsorted(w.index, side="left") - 1; return pd.Series(r.values[idx], index=w.index)


def yahoo_win(tk):
    df = EC.yahoo(tk); loc = df.index.tz_convert("America/New_York"); d = df[loc.minute == 0]; loc = d.index.tz_convert("America/New_York"); day = loc.normalize().tz_localize(None)
    a = pd.Series(d.o.values[loc.hour == 1], index=day[loc.hour == 1]); b = pd.Series(d.c.values[loc.hour == 3], index=day[loc.hour == 3]); w = np.log(b / a).dropna(); return w[w.index.dayofweek < 5]


def main():
    bp = lambda x: f"{1e4 * x:+.2f} 點子"  # noqa: E731
    w = LF.win("USA500IDXUSD", "America/New_York", (1, 2, 3)); p = prev_ret(w, "^GSPC"); a, b = w[p <= -0.01], w[p > -0.01]; a21 = a[a.index >= "2021-01-01"]; tw = welch(a, b)
    ok = a.mean() > 0 and ts(a) >= 2.5 and a21.mean() > 0 and a21.mean() >= a.mean() / 2 and tw >= 2; v = "✅ 支持" if ok else ("❌ 證偽" if a.mean() <= 0 else "未能判斷")
    out = ["# #1591–#1592：假設 H25 標普大跌日之後嘅隔夜漂移（紐約 01:00–04:00 做多）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy USA500 每小時買入價 {w.index[0]:%Y-%m}–{w.index[-1]:%Y-%m}；訊號＝之前一個 ^GSPC 日回報；1 點子＝0.01%；只讀研究", "",
           "## #1591 驗證", "", "| 條件 | 次數 | 每次平均（t） | 2021 之前 | 2021 之後（t） | 勝率 |", "|---|---|---|---|---|---|"]

    def row(lab, x):
        x1, x2 = x[x.index < "2021-01-01"], x[x.index >= "2021-01-01"]; out.append(f"| {lab} | {len(x)} | {bp(x.mean())}（t {ts(x):+.2f}） | {bp(x1.mean())} | {bp(x2.mean())}（t {ts(x2):+.2f}） | {100 * (x > 0).mean():.0f}% |")
    row("**前一日 ≤ −1%（主檢驗）**", a); row("其他日子", b); row("無條件（全部日子）", w); row("前一日 ≤ −0.5%（描述）", w[p <= -0.005]); row("前一日 ≤ −2%（描述）", w[p <= -0.02]); row("前一日 ≥ +1%（描述）", w[p >= 0.01])
    out += ["", f"- 大跌日之後 − 其他日子：Welch t {tw:+.2f}；判決：**{v}**", ""]
    n = a - COST; n21 = n[n.index >= "2021-01-01"]; wq = LF.win("USATECHIDXUSD", "America/New_York", (1, 2, 3)); pq = prev_ret(wq, "^NDX"); aq = wq[pq <= -0.01]
    yrs = (w.index[-1] - w.index[0]).days / 365.25; ok92 = v.startswith("✅") and n.mean() > 0 and ts(n) >= 2 and n21.mean() > 0 and aq.mean() > 0
    out += ["## #1592 扣成本同獨立核對", "", f"- 扣 0.012%：每次 {bp(n.mean())}（t {ts(n):+.2f}）；2021 之後 {bp(n21.mean())}（t {ts(n21):+.2f}）；每年 {len(a) / yrs:.0f} 次、每年合計 {100 * n.sum() / yrs:+.2f}%（冇槓桿）",
            f"- 納指 USATECH（^NDX ≤ −1% 之後）：{len(aq)} 次，每次 {bp(aq.mean())}（t {ts(aq):+.2f}）；2021 之後 {bp(aq[aq.index >= '2021-01-01'].mean())}"]
    try:
        y = yahoo_win("ES=F"); py = prev_ret(y, "^GSPC"); ya = y[py <= -0.01]; j = ya.index.intersection(a.index)
        out.append(f"- 標普期貨 ES=F 成交價（{y.index[0]:%Y-%m}–{y.index[-1]:%Y-%m}）：大跌日之後 {len(ya)} 次，每次 {bp(ya.mean())}（t {ts(ya):+.2f}）；Dukascopy 同一批日子 {bp(a[j].mean())}（{len(j)} 次）；無條件 {bp(y.mean())}（t {ts(y):+.2f}）")
    except Exception as exc:  # noqa: BLE001
        out.append(f"- ES=F 攞唔到：{str(exc)[:80]}")
    out += [f"- 判決：**{'✅ 合格' if ok92 else '❌ 唔合格'}**", "", "- 逐年（大跌日之後，未扣成本，點子／次〔次數〕）：" + "、".join(f"{y_} {1e4 * x.mean():+.0f}〔{len(x)}〕" for y_, x in a.groupby(a.index.year)), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
