"""[IDEAS #11003] 假設 R4：內地休市前兩個港股交易日恒指偏強——控制香港假期前兩日之後仲有冇。
規格同門檻以 IDEAS 預先登記為準（11-16 UTC），只測一次。
用法：HK_K1M_DIR=<快取> python3 research/strategy_search/precn_11003.py → PRECN_11003.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkctrl_1661 as HC      # noqa: E402  Newey-West
import hkexpiry_11000 as HX   # noqa: E402  盈富 1 分鐘
import hkreopen_1658 as HR    # noqa: E402  Yahoo 日線

OUT = os.path.join(HERE, "PRECN_11003.md")


def ts(x):
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    hs = HR.yahoo_ohlcv("^HSI"); sh = HR.yahoo_ohlcv("000001.SS")
    c = hs.c[(hs.index >= "2000-01-01") & (hs.index <= "2026-10-31")]; r = c.pct_change().dropna(); d = r.index
    hol = ~d.isin(sh.index)
    # 內地休市段（同 #1735）
    blk = (hol != np.roll(hol, 1)).cumsum(); segs = []
    for b in np.unique(blk[hol]):
        k = np.where((blk == b) & hol)[0]
        if k[0] >= 5:
            segs.append(k)
    pre2 = np.zeros(len(d), bool)
    for k in segs:
        pre2[k[0] - 2:k[0]] = True
    pre2 &= ~hol
    # 香港假期前兩日：下一個交易日之前有平日冇開市
    allwk = pd.bdate_range(d[0], d[-1] + pd.Timedelta(days=10))
    hkclosed = set(allwk.difference(c.index))
    nxt_closed = np.array([any(x in hkclosed for x in pd.bdate_range(d[i] + pd.Timedelta(days=1), (d[i + 1] if i + 1 < len(d) else d[i] + pd.Timedelta(days=4)) - pd.Timedelta(days=1))) for i in range(len(d))])
    hkpre2 = np.zeros(len(d), bool)
    for i in np.where(nxt_closed)[0]:
        hkpre2[max(0, i - 1):i + 1] = True
    m = d.to_period("M"); kk = pd.Series(range(len(d)), index=d).groupby(m).cumcount().values
    kr = pd.Series(range(len(d)), index=d)[::-1].groupby(m[::-1]).cumcount()[::-1].values
    tom = (kk < 3) | (kr == 0); wk = d.dayofweek
    cols = {"pre2": pre2, "hkpre2": hkpre2, "cnhol": hol, "tom": tom, **{f"w{i}": wk == i for i in range(4)}}
    X = np.column_stack([np.ones(len(d))] + [v.astype(float) for v in cols.values()])
    b, t = HC.nw(X, r.values)
    only = r[pre2 & ~hkpre2]; both = r[pre2 & hkpre2]; hkonly = r[hkpre2 & ~pre2]
    robust = b[1] >= 0.0015 and t[1] >= 2.5 and only.mean() > 0 and ts(only) >= 2.0
    out = ["# #11003：假設 R4 內地休市前兩日恒指偏強——控制香港假期前兩日", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 恒指日線 2000-01–2026-10；內地休市段 {len(segs)} 段；Newey-West 5 期；只讀研究，只測一次；同一批數據 #1735 已睇過，只算穩健性檢驗", "",
           "| 變數 | 系數 | t | 日數 |", "|---|---|---|---|"]
    for j, (k, v) in enumerate(cols.items(), start=1):
        if k in ("pre2", "hkpre2", "cnhol", "tom"):
            lab = {"pre2": "**內地休市前兩日**", "hkpre2": "香港假期前兩日", "cnhol": "內地休市日", "tom": "月頭窗口"}[k]
            out.append(f"| {lab} | {pc(b[j])} | {t[j]:+.2f} | {int(v.sum())} |")
    out += ["", "| 分組（冇控制） | 平均 | t | 日數 |", "|---|---|---|---|",
            f"| 內地休市前兩日、唔係香港假期前兩日 | {pc(only.mean())} | {ts(only):+.2f} | {len(only)} |",
            f"| 兩樣都係 | {pc(both.mean())} | {ts(both):+.2f} | {len(both)} |",
            f"| 只係香港假期前兩日 | {pc(hkonly.mean())} | {ts(hkonly):+.2f} | {len(hkonly)} |",
            f"| 其他日子 | {pc(r[~pre2 & ~hkpre2 & ~hol].mean())} | | {int((~pre2 & ~hkpre2 & ~hol).sum())} |", "",
            f"- 按 2000–2014／2015–2026：唔係香港假期前嘅 pre2 平均 {pc(only[only.index < '2015-01-01'].mean())}／{pc(only[only.index >= '2015-01-01'].mean())}",
            f"- 穩健關：{'✓' if robust else '✗'}（pre2 系數 ≥ +0.15%、t ≥ 2.5；唔係香港假期前嘅 pre2 平均 > 0、t ≥ 2.0）", ""]
    trade = False
    if robust:
        E = HX.load("2800"); px = E.close
        rows = []
        for k in segs:
            s0 = d[k[0]]
            if s0 < pd.Timestamp("2018-11-20"):
                continue
            pos = px.index.searchsorted(s0)
            if pos >= 3:
                rows.append((s0, px.iloc[pos - 1] / px.iloc[pos - 3] - 1))
        T = pd.Series(dict(rows))
        l3, l12 = T[T.index >= "2023-11-01"], T[T.index >= "2025-11-01"]
        trade = T.mean() > 0 and l3.sum() > 0 and l12.sum() > 0
        out += ["## 交易關（盈富：提早兩日入場多出嘅兩日）", "", f"- {len(T)} 段，每段平均 {pc(T.mean())}（t {ts(T):+.2f}）；最近 3 年合計 {pc(l3.sum())}（{len(l3)}）；最近 12 個月 {pc(l12.sum())}（{len(l12)}）；{'✓' if trade else '✗'}", ""]
    verdict = "✅ 穩健而且交易關過" if robust and trade else ("🟡 穩健但交易關唔過" if robust else "❌ 唔穩健（門檻唔過；偏強集中喺同時係香港假期前嘅日子）")
    out += [f"## 判決：**{verdict}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
