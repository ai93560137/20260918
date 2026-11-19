"""[IDEAS #11096] 獨立重跑：NQ 15 分鐘 K=8 只做多觸價通道突破（原研究喺分支 claude/gifted-carson-v2tvhw research_intraday/）。
規格同判級以 IDEAS 預先登記為準（11-18 00:50 UTC），只測一次。本檔係獨立寫嘅實作（冇抄原引擎），定義照原 intraday_channel.py。
數據：GCS xau/sig/cache/mt5x/<SYM>_m1_<年>.npz（fixmin_1700.DC，只讀）；富途 HSImain 1 分鐘（本機 LOCAL_DATA_DIR/futu/k1m/m_<年>.csv）。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/nq15k8_11096.py → NQ15K8_11096.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM   # noqa: E402

OUT = os.path.join(HERE, "NQ15K8_11096.md")
K1M = os.path.join(os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data"), "futu", "k1m")
SPLIT, L3, L12 = "2024-07-01", "2023-11-01", "2025-11-01"


def mt5(sym):
    parts = [FM.DC.get(f"mt5x/{sym}_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]; parts = [p for p in parts if p is not None]
    t = np.concatenate([p["t"] for p in parts]).astype(np.int64); g = lambda k: np.concatenate([p[k] for p in parts]).astype(float)  # noqa: E731
    o, h, l = g("o"), g("h"), g("l"); k = np.argsort(t, kind="stable"); t, o, h, l = t[k], o[k], h[k], l[k]; u = np.r_[True, np.diff(t) > 0]
    return t[u], o[u], h[u], l[u]


def hsi():
    d = pd.concat([pd.read_csv(os.path.join(K1M, f"m_{y}.csv"), usecols=["time_hkt", "open", "high", "low"]) for y in range(2018, 2027)])
    ts_ = (pd.to_datetime(d.time_hkt) - pd.Timedelta(minutes=1)).values.astype("datetime64[s]").astype(np.int64)   # 11-18 修正：pandas 3 預設微秒，第一次跑除錯單位（恒指只得 9 筆）
    df = pd.DataFrame({"t": ts_, "o": d.open.values, "h": d.high.values, "l": d.low.values}).drop_duplicates("t").sort_values("t")
    return df.t.values.astype(np.int64), df.o.values, df.h.values, df.l.values


def sim(t, o, h, l, cost, k=8, tf=900):
    b = t // tf; ub, start = np.unique(b, return_index=True); end = np.r_[start[1:], len(t)]
    bh = np.array([h[a:z].max() for a, z in zip(start, end)]); bl = np.array([l[a:z].min() for a, z in zip(start, end)])
    up = pd.Series(bh).rolling(k).max().shift(1).values; dn = pd.Series(bl).rolling(k).min().shift(1).values
    idx = np.searchsorted(ub, b); U, D = up[idx], dn[idx]
    pos, entry, et, tr = 0, 0.0, 0, []
    for i in range(len(t)):
        if U[i] != U[i] or D[i] != D[i]:
            continue
        hu = h[i] >= U[i] and pos == 0; hd = l[i] <= D[i] and pos == 1
        if hu and hd:
            if abs(o[i] - U[i]) <= abs(o[i] - D[i]):
                hd = False
            else:
                hu = False
        if hu:
            pos, entry, et = 1, max(o[i], U[i]), t[i]
        elif hd:
            tr.append((t[i], min(o[i], D[i]) - entry - cost)); pos = 0
    s = pd.Series([x[1] for x in tr], index=pd.to_datetime([x[0] for x in tr], unit="s"))
    return s


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def streak(x):
    m = c = 0
    for v in x:
        c = c + 1 if v < 0 else 0; m = max(m, c)
    return m


def main():
    t, o, h, l = mt5("NAS100")
    R = {c: sim(t, o, h, l, c) for c in (0.75, 1.0, 1.5)}; X = R[0.75]
    A, B = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= L3], X[X.index >= L12]
    G = sim(*mt5("GER40"), 1.0); U = sim(*mt5("UK100"), 1.0); H = sim(*hsi(), 2.0)
    cross = sum(v.mean() > 0 for v in (G, U, H))
    q = (X.mean() > 0 and ts(X) >= 2.5 and A.mean() > 0 and B.mean() > 0 and B.mean() >= 0.8 * A.mean() and l3.sum() > 0 and l12.sum() > 0 and R[1.5].mean() > 0 and cross >= 2)
    obs = X.sum() > 0 and l3.sum() > 0 and l12.sum() > 0
    grade = "✅ 合格" if q else ("🟡 觀察級（唔提真倉）" if obs else "❌ 唔合格")
    top10 = X.sort_values(ascending=False).head(10).sum() / X.sum() if X.sum() > 0 else float("nan")
    out = ["# #11096：獨立重跑 NQ 15 分鐘 K=8 只做多通道突破", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 MT5 NAS100 1 分鐘 {X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；獨立實作，定義照原研究；損益單位＝指數點（按平倉時間）；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**成本 0.75 全期**", X), ("成本 1.0", R[1.0]), ("成本 1.5", R[1.5]), ("前半（–2024-06，0.75）", A), ("後半（2024-07 起，0.75）", B),
                   ("最近 3 年（0.75）", l3), ("最近 12 個月（0.75）", l12), ("GER40（1.0）", G), ("UK100（1.0）", U), ("恒指期貨主連 2018–2026（2.0）", H)):
        out.append(f"| {lab} | {len(x)} | {x.mean():+.2f} 點 | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {x.sum():+,.0f} 點 |")
    out += ["", "- 按年（成本 0.75／1.5）：" + "、".join(f"{y} {g.sum():+,.0f}／{R[1.5][R[1.5].index.year == y].sum():+,.0f}（{len(g)}）" for y, g in X.groupby(X.index.year)),
            f"- 最長連蝕 {streak(X)} 筆（0.75）；頭 10 筆贏單佔總利 {100 * top10:.0f}%", "",
            f"## 判級：**{grade}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
