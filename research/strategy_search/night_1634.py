"""[IDEAS #1634] 假設 H49：散戶熱門股嘅隔夜溢價（收市買、開市賣）有冇加強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/night_1634.py → NIGHT_1634.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import batch6_1462 as B6   # noqa: E402
import premia_1453 as PM   # noqa: E402

OUT = os.path.join(HERE, "NIGHT_1634.md")
TREAT = ["TSLA", "NVDA", "AMD", "AAPL", "AMZN", "NFLX", "META", "GME", "AMC", "PLTR"]
CTRL = ["JPM", "XOM", "JNJ", "PG", "WMT", "KO", "UNH", "HD"]
COST = 0.0005


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 30 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def one(tk):
    PM.series(tk); f = B6.ohlc(tk); f = f[(f.o > 0) & (f.c > 0)]; f = f[(f.index >= "2010-01-01") & (f.index <= "2026-10-31")]
    on = f.o / f.c.shift(1) - 1; idd = f.c / f.o - 1; ok = on.notna() & (on.abs() < 0.5) & (idd.abs() < 0.5); return on[ok], idd[ok]     # 拆股日 Yahoo 已調整開高低收；極端值剔走


def main():
    bp = lambda x: f"{1e4 * x:+.1f}"  # noqa: E731
    X = {tk: one(tk) for tk in TREAT + CTRL}; ON = lambda tks: pd.DataFrame({tk: X[tk][0] for tk in tks}).mean(axis=1).dropna(); ID = lambda tks: pd.DataFrame({tk: X[tk][1] for tk in tks}).mean(axis=1).dropna()  # noqa: E731
    tn, ti, cn = ON(TREAT), ID(TREAT), ON(CTRL); P = lambda s, a, b: s[(s.index >= a) & (s.index <= b)]  # noqa: E731
    n1, n2 = P(tn, "2010-01-01", "2018-12-31"), P(tn, "2019-01-01", "2026-10-31"); n2a, n2b = P(tn, "2019-01-01", "2022-12-31"), P(tn, "2023-01-01", "2026-10-31"); i2 = P(ti, "2019-01-01", "2026-10-31"); c2 = P(cn, "2019-01-01", "2026-10-31")
    sup = n2.mean() > 0 and ts(n2) >= 3 and welch(n2, i2) >= 2 and welch(n2, c2) >= 2; keep = n2.mean() >= 0.75 * n1.mean() and n2b.mean() >= 0.75 * n2a.mean(); net = n2 - COST; mon = net.mean() > 0 and ts(net) >= 2 and (n2b - COST).mean() > 0
    out = ["# #1634：假設 H49 散戶熱門股嘅隔夜溢價（收市買、開市賣）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線開市／收市價；面板等權；單位：點子（0.01%）／日；只讀研究", "",
           "| 組別／期間 | 日數 | 隔夜（t） | 日間（t） |", "|---|---|---|---|"]
    for lab, tks in (("處理組（散戶熱門）", TREAT), ("對照組", CTRL)):
        a, b = ON(tks), ID(tks)
        for nm, lo, hi in (("2010–2018", "2010-01-01", "2018-12-31"), ("2019–2022", "2019-01-01", "2022-12-31"), ("2023–2026", "2023-01-01", "2026-10-31")):
            x, y = P(a, lo, hi), P(b, lo, hi); out.append(f"| {lab} {nm} | {len(x)} | {bp(x.mean())}（{ts(x):+.2f}） | {bp(y.mean())}（{ts(y):+.2f}） |")
    out += ["", f"- 2019–2026 處理組：隔夜 − 日間 Welch t {welch(n2, i2):+.2f}；處理組隔夜 − 對照組隔夜 Welch t {welch(n2, c2):+.2f}", f"- 支持 {'✓' if sup else '✗'}、冇減弱 {'✓' if keep else '✗'}、賺錢 {'✓' if mon else '✗'}（每晚扣 0.05%：{bp(net.mean())} 點子，t {ts(net):+.2f}；2023 後 {bp((n2b - COST).mean())}） → **{'✅ 有發現' if (sup and keep and mon) else '❌ 冇發現'}**", "",
            "| 股票 | 2019–2026 隔夜（t） | 日間（t） | 2023 後隔夜 |", "|---|---|---|---|"]
    for tk in TREAT + CTRL:
        a, b = P(X[tk][0], "2019-01-01", "2026-10-31"), P(X[tk][1], "2019-01-01", "2026-10-31"); out.append(f"| {tk}{'' if tk in TREAT else '（對照）'} | {bp(a.mean())}（{ts(a):+.2f}） | {bp(b.mean())}（{ts(b):+.2f}） | {bp(P(X[tk][0], '2023-01-01', '2026-10-31').mean())} |")
    out += [""]; open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
