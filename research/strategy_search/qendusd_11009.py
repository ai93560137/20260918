"""[IDEAS #11009] 假設 R10：季尾最後 5 個營業日美元偏強、新季頭 3 日回吐。規格同門檻以 IDEAS 預先登記為準（11-16 21:55 UTC），只測一次。
用法：python3 research/strategy_search/qendusd_11009.py → QENDUSD_11009.md"""
import datetime as dt
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "QENDUSD_11009.md")
MD = os.path.join(HERE, "..", "macro_data")
# (檔名, True＝報價係每美元外幣 → 美元回報＝pct_change；False＝每外幣美元 → 美元回報＝−pct_change 近似用倒數)
MAIN = {"EUR": ("DEXUSEU", False), "JPY": ("DEXJPUS", True), "GBP": ("DEXUSUK", False), "CHF": ("DEXSZUS", True),
        "AUD": ("DEXUSAL", False), "NZD": ("DEXUSNZ", False), "CAD": ("DEXCAUS", True)}
XCHK = {"NOK": ("DEXNOUS", True), "SEK": ("DEXSDUS", True)}
COST = 0.00008


def usd(code, per_usd):
    s = pd.read_csv(os.path.join(MD, f"fred_{code}.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna()
    s.index = pd.to_datetime(s.index); s = s[(s.index >= "1998-12-01") & (s.index <= "2026-10-31")]
    x = s if per_usd else 1.0 / s
    return np.log(x).diff()


def ts(x):
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else float("nan")


def welch(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def windows(r):
    """每個月：最後 5 個營業日累計（索引＝月份）同下個月頭 3 個營業日累計。"""
    m = r.index.to_period("M"); last5 = r.groupby(m).apply(lambda g: g.iloc[-5:].sum())
    first3 = r.groupby(m).apply(lambda g: g.iloc[:3].sum())
    return last5, first3.shift(-1)


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    R = pd.DataFrame({k: usd(*v) for k, v in MAIN.items()}).dropna(how="all")
    B = R.mean(axis=1).dropna(); B = B[B.index >= "1999-01-01"]
    L5, F3 = windows(B); L5 = L5[L5.index <= pd.Period("2026-09", "M")]
    isQ = L5.index.month.isin([3, 6, 9, 12])
    Q, N = L5[isQ], L5[~isQ]; F = F3[F3.index.month.isin([3, 6, 9, 12])].dropna()
    QA, NA = Q[Q.index.year < 2015], N[N.index.year < 2015]; QB, NB = Q[Q.index.year >= 2015], N[N.index.year >= 2015]
    dA, dB = QA.mean() - NA.mean(), QB.mean() - NB.mean()
    xres = {}
    for k, v in XCHK.items():
        x = usd(*v).dropna(); x = x[x.index >= "1999-01-01"]; l5, _ = windows(x); l5 = l5[l5.index <= pd.Period("2026-09", "M")]
        q = l5.index.month.isin([3, 6, 9, 12]); xres[k] = (l5[q].mean() - l5[~q].mean(), welch(l5[q], l5[~q]))
    net = Q - COST   # 籃子每對來回 0.008%，等權籃子成本＝0.008%
    l3, l12 = net[net.index >= pd.Period("2023-10", "M")], net[net.index >= pd.Period("2025-11", "M")]
    tw = welch(Q, N)
    c1 = tw >= 2.5 and Q.mean() > 0; c2 = dB > 0 and dB >= 0.8 * dA; c3 = F.mean() < 0 and ts(F) <= -1.5
    c4 = all(v[0] > 0 for v in xres.values()); c5 = l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11009：假設 R10 季尾美元資金需求", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；FRED 每日中午匯率；美元籃子＝七種貨幣等權（美元升為正）；1999-01–2026-09；只讀研究，只測一次", "",
           "| 組 | 次數 | 平均 | t |", "|---|---|---|---|",
           f"| Q 季尾月最後 5 日 | {len(Q)} | {pc(Q.mean())} | {ts(Q):+.2f} |", f"| N 其他月最後 5 日 | {len(N)} | {pc(N.mean())} | {ts(N):+.2f} |",
           f"| Q − N | | {pc(Q.mean() - N.mean())} | Welch {tw:+.2f} |",
           f"| 前半 1999–2014：Q − N | {len(QA)} | {pc(dA)} | Welch {welch(QA, NA):+.2f} |", f"| 後半 2015–2026：Q − N | {len(QB)} | {pc(dB)} | Welch {welch(QB, NB):+.2f} |",
           f"| 新季頭 3 日 | {len(F)} | {pc(F.mean())} | {ts(F):+.2f} |", "",
           "- 跨市場：" + "、".join(f"{k} Q − N {pc(v[0])}（Welch {v[1]:+.2f}）" for k, v in xres.items()),
           f"- 交易版（扣 0.008%）：每次淨 {pc(net.mean())}；最近 3 年 {pc(l3.sum())}（{len(l3)}）；最近 12 個月 {pc(l12.sum())}（{len(l12)}）",
           f"- (1) {'✓' if c1 else '✗'}；(2) 後半 ≥ 前半 0.8：{'✓' if c2 else '✗'}；(3) 季初回吐 t ≤ −1.5：{'✓' if c3 else '✗'}；(4) NOK／SEK：{'✓' if c4 else '✗'}；(5) 最近 3 年／12 個月：{'✓' if c5 else '✗'}",
           "- 按年 Q 平均：" + "、".join(f"{y} {pc(g.mean())}" for y, g in Q.groupby(Q.index.year)), "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
