"""[IDEAS #1629] 假設 H44：比特幣現貨 ETF 上市（2024-01-11）之後，紐約 16:00 定價前兩個鐘嘅規律。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/btcetf_1629.py → BTCETF_1629.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "BTCETF_1629.md")
CUT = "2024-01-11"


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 30 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda x: f"{1e4 * x:+.1f}"  # noqa: E731
    s, _ = FX.load("BTCUSD"); loc = s.index.tz_convert("America/New_York"); df = pd.DataFrame({"r": s.values, "h": loc.hour, "d": loc.normalize().tz_localize(None)}); df = df[(df.d.dt.dayofweek < 5) & (df.d <= "2026-10-31")]
    piv = df.pivot_table(index="d", columns="h", values="r", aggfunc="sum"); w = (piv[14] + piv[15]).dropna(); pre, post = w[w.index < CUT], w[w.index >= CUT]; h = len(post) // 2; p1, p2 = post.iloc[:h], post.iloc[h:]; tw = welch(post, pre)
    a = abs(ts(post)) >= 3; b = abs(tw) >= 2 and np.sign(tw) == np.sign(post.mean()); c = np.sign(p2.mean()) == np.sign(post.mean()) and abs(p2.mean()) >= 0.75 * abs(p1.mean()); n = np.sign(post.mean()) * post - 0.0010
    out = ["# #1629：假設 H44 比特幣現貨 ETF 上市之後，紐約 16:00 定價前兩個鐘", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy BTCUSD 每小時買入價 {w.index[0]:%Y-%m}–{w.index[-1]:%Y-%m}；只計平日；單位：點子（0.01%）；只讀研究", "",
           "| 期間 | 日數 | 紐約 14–16 點（t） |", "|---|---|---|", f"| ETF 之前（–2024-01-10） | {len(pre)} | {bp(pre.mean())}（{ts(pre):+.2f}） |", f"| ETF 之後 | {len(post)} | {bp(post.mean())}（{ts(post):+.2f}） |", f"| 之後前半／後半 | {len(p1)}／{len(p2)} | {bp(p1.mean())}／{bp(p2.mean())} |", "",
           f"- 之後 − 之前 Welch t {tw:+.2f}；三個條件：有規律 {'✓' if a else '✗'}、新出現 {'✓' if b else '✗'}、冇減弱 {'✓' if c else '✗'} → **{'✅ 有發現' if (a and b and c) else '❌ 冇發現'}**；扣 0.10%：{bp(n.mean())} 點子（t {ts(n):+.2f}）", "",
           "| 紐約時間 | " + " | ".join(f"{k}–{k + 1}" for k in range(9, 18)) + " |", "|---|" + "---|" * 9]
    for lab, sel in (("之前（t）", piv.index < CUT), ("之後（t）", piv.index >= CUT)):
        out.append(f"| {lab} | " + " | ".join(f"{bp(piv[k][sel].mean())}（{ts(piv[k][sel]):+.1f}）" for k in range(9, 18)) + " |")
    out += [""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
