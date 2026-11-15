"""[IDEAS #1631] 假設 H46：零日期權年代（2022-05 起），標普日內走勢到最後一個鐘係延續定反轉。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/zdte_1631.py → ZDTE_1631.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eurcheck_1590 as EC  # noqa: E402
import fixusd_1571 as FX    # noqa: E402

OUT = os.path.join(HERE, "ZDTE_1631.md")
CUT = "2022-05-01"


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 30 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    s, _ = FX.load("USA500IDXUSD"); loc = s.index.tz_convert("America/New_York"); df = pd.DataFrame({"r": s.values, "h": loc.hour, "d": loc.normalize().tz_localize(None)}); df = df[(df.d.dt.dayofweek < 5) & (df.d <= "2026-10-31")]
    piv = df.pivot_table(index="d", columns="h", values="r", aggfunc="sum")[[10, 11, 12, 13, 14, 15]].dropna(); sig = piv[[10, 11, 12, 13, 14]].sum(axis=1); x = (np.sign(sig) * piv[15])[sig != 0]
    pre, post = x[x.index < CUT], x[x.index >= CUT]; h = len(post) // 2; p1, p2 = post.iloc[:h], post.iloc[h:]; tw = welch(post, pre); sg = np.sign(post.mean())
    a = abs(ts(post)) >= 3; b = abs(tw) >= 2 and np.sign(tw) == sg; c = np.sign(p2.mean()) == sg and abs(p2.mean()) >= 0.75 * abs(p1.mean()); n = sg * post - 0.00012; big = sig.abs() >= 0.005
    out = ["# #1631：假設 H46 零日期權年代，標普日內走勢到最後一個鐘係延續定反轉", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy USA500 每小時買入價 {x.index[0]:%Y-%m}–{x.index[-1]:%Y-%m}；訊號＝紐約 10–15 點方向，目標＝15–16 點；正＝延續、負＝反轉；單位：點子；只讀研究", "",
           "| 期間 | 日數 | 延續回報（t） | 只計 10–15 點升跌 ≥ 0.5% 嘅日子（t，日數） |", "|---|---|---|---|"]
    for lab, y in (("0DTE 之前（–2022-04）", pre), ("0DTE 之後", post), ("之後前半", p1), ("之後後半", p2)):
        yb = y[big.reindex(y.index).fillna(False)]; out.append(f"| {lab} | {len(y)} | {bp(y.mean())}（{ts(y):+.2f}） | {bp(yb.mean())}（{ts(yb):+.2f}，{len(yb)}） |")
    out += ["", f"- 之後 − 之前 Welch t {tw:+.2f}；有規律 {'✓' if a else '✗'}、新出現 {'✓' if b else '✗'}、冇減弱 {'✓' if c else '✗'} → **{'✅ 有發現' if (a and b and c) else '❌ 冇發現'}**；按之後方向做扣 0.012%：{bp(n.mean())} 點子（t {ts(n):+.2f}）"]
    try:
        y = EC.yahoo("ES=F"); ny = y.index.tz_convert("America/New_York"); y = y[ny.minute == 0]; ny = y.index.tz_convert("America/New_York"); d = ny.normalize().tz_localize(None)
        o10 = pd.Series(y.o.values[ny.hour == 10], index=d[ny.hour == 10]); c14 = pd.Series(y.c.values[ny.hour == 14], index=d[ny.hour == 14]); c15 = pd.Series(y.c.values[ny.hour == 15], index=d[ny.hour == 15])
        z = (np.sign(np.log(c14 / o10)) * np.log(c15 / c14)).dropna(); out.append(f"- 標普期貨 ES=F 成交價（{z.index[0]:%Y-%m}–{z.index[-1]:%Y-%m}，{len(z)} 日）：{bp(z.mean())} 點子（t {ts(z):+.2f}）")
    except Exception as exc:  # noqa: BLE001
        out.append(f"- ES=F 攞唔到：{str(exc)[:60]}")
    out += [""]; open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
