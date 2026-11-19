"""[IDEAS #11098] NQ 15 分鐘 K=8 只做多，只喺美股正常時段開倉、16:00 前全平、唔過夜。規格以 IDEAS 預先登記為準（11-18 01:30 UTC），只測一次。
另附 #11096 全時段版用 MT5 實際成本（spread 1.0／1.5／2.3 × swap 6 點／晚、三倍日 18）嘅敏感度（非登記）。
數據：GCS xau/sig/cache/mt5x/NAS100_m1（只讀；存檔時間係 UTC，已核對）。
用法：python3 research/strategy_search/nq15rth_11098.py → NQ15RTH_11098.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM   # noqa: E402

OUT = os.path.join(HERE, "NQ15RTH_11098.md")
L3, L12 = "2023-11-01", "2025-11-01"


def load():
    parts = [FM.DC.get(f"mt5x/NAS100_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]; parts = [p for p in parts if p is not None]
    t = np.concatenate([p["t"] for p in parts]).astype(np.int64); g = lambda k: np.concatenate([p[k] for p in parts]).astype(float)  # noqa: E731
    o, h, l, c = g("o"), g("h"), g("l"), g("c"); k = np.argsort(t, kind="stable"); t, o, h, l, c = t[k], o[k], h[k], l[k], c[k]; u = np.r_[True, np.diff(t) > 0]
    return t[u], o[u], h[u], l[u], c[u]


def bands(t, h, l, k=8, tf=900):
    b = t // tf; ub, st = np.unique(b, return_index=True); en = np.r_[st[1:], len(t)]
    bh = np.array([h[a:z].max() for a, z in zip(st, en)]); bl = np.array([l[a:z].min() for a, z in zip(st, en)])
    up = pd.Series(bh).rolling(k).max().shift(1).values; dn = pd.Series(bl).rolling(k).min().shift(1).values; idx = np.searchsorted(ub, b)
    return up[idx], dn[idx]


def sim(t, o, h, l, c, U, D, rth):
    et = pd.to_datetime(t, unit="s", utc=True).tz_convert("America/New_York"); mins = (et.hour * 60 + et.minute).values; wd = et.dayofweek.values; day = et.date
    pos, rows = 0, []
    for i in range(len(t)):
        if pos and rth and (mins[i] >= 15 * 60 + 59 or day[i] != eday):
            px = c[i] if mins[i] >= 15 * 60 + 59 and day[i] == eday else o[i]
            rows.append((t0, t[i], px - e)); pos = 0; continue
        if U[i] != U[i] or D[i] != D[i]:
            continue
        hu = h[i] >= U[i] and pos == 0; hd = l[i] <= D[i] and pos == 1
        if hu and rth and not (wd[i] < 5 and 9 * 60 + 30 <= mins[i] <= 15 * 60 + 44):
            hu = False
        if hu and hd:
            if abs(o[i] - U[i]) <= abs(o[i] - D[i]):
                hd = False
            else:
                hu = False
        if hu:
            pos, e, t0, eday = 1, max(o[i], U[i]), t[i], day[i]
        elif hd:
            rows.append((t0, t[i], min(o[i], D[i]) - e)); pos = 0
    return pd.DataFrame(rows, columns=["et", "xt", "g"])


def rollovers(R, triple):
    """每筆持倉跨過幾多次券商日結（美東 17:00），按 6 點／晚、三倍日 18 點計 swap；星期六日唔計。"""
    out = []
    for a, b in zip(R.et, R.xt):
        A = pd.Timestamp(a, unit="s", tz="UTC").tz_convert("America/New_York"); B = pd.Timestamp(b, unit="s", tz="UTC").tz_convert("America/New_York")
        cost = 0.0; d = (A - pd.Timedelta(hours=17)).normalize() + pd.Timedelta(hours=17)
        if d <= A:
            d += pd.Timedelta(days=1)
        while d <= B:
            if d.dayofweek < 5:
                cost += 18.0 if d.dayofweek == triple else 6.0
            d += pd.Timedelta(days=1)
        out.append(cost)
    return np.array(out)


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    t, o, h, l, c = load(); U, D = bands(t, h, l)
    R = sim(t, o, h, l, c, U, D, True); R.index = pd.to_datetime(R.xt, unit="s")
    X = {s: R.g - s for s in (1.0, 1.5, 2.3)}; M = X[1.5]; l3, l12 = M[M.index >= L3], M[M.index >= L12]
    ok = M.mean() > 0 and ts(M) >= 2.5 and l3.sum() > 0 and l12.sum() > 0
    out = ["# #11098：NQ 15 分鐘 K=8 只做多——只做美股正常時段、唔過夜", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 MT5 NAS100 1 分鐘（UTC，已核對）{R.index[0]:%Y-%m}–{R.index[-1]:%Y-%m}；開倉美東 09:30–15:44、15:59 前全平；損益＝指數點；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("spread 1.0", X[1.0]), ("**spread 1.5（主判）**", M), ("spread 2.3", X[2.3]), ("最近 3 年（1.5）", l3), ("最近 12 個月（1.5）", l12)):
        out.append(f"| {lab} | {len(x)} | {x.mean():+.2f} 點 | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {x.sum():+,.0f} 點 |")
    out += ["", "- 按年（1.5）：" + "、".join(f"{y} {g.sum():+,.0f}（{len(g)}）" for y, g in M.groupby(M.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    # #11096 全時段敏感度（非登記）
    F = sim(t, o, h, l, c, U, D, False); out += ["## 附：#11096 全時段版用 MT5 實際成本（敏感度，非預先登記）", "",
                                               f"- 全時段 {len(F)} 筆；swap 6 點／晚（好倉）、三倍日 18 點；券商日結＝美東 17:00；週末唔計", "",
                                               "| spread | swap 三倍日 | 每筆淨 | t | 最近 3 年 | 最近 12 個月 |", "|---|---|---|---|---|---|"]
    F.index = pd.to_datetime(F.xt, unit="s")
    for tri, lab in ((2, "星期三"), (4, "星期五")):
        sw = rollovers(F, tri)
        for s in (1.0, 1.5, 2.3):
            x = F.g - s - sw
            out.append(f"| {s} | {lab} | {x.mean():+.2f} 點 | {ts(x):+.2f} | {x[x.index >= L3].sum():+,.0f} | {x[x.index >= L12].sum():+,.0f} |")
    out += ["", f"- 全時段每筆平均 swap：{rollovers(F, 4).mean():.2f} 點（三倍日星期五）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
