"""[IDEAS #11094] 假設 R86：恒指期貨 5 分鐘成交量急增之後 30 分鐘順方向延續。規格同門檻以 IDEAS 預先登記為準（11-18 00:42 UTC），只測一次。
數據：富途存檔 1 分鐘（GCS futu/research/k1m/HSImain、2800，只讀；本機 LOCAL_DATA_DIR/futu/k1m/m_<年>.csv、e_<年>.csv）。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/volspike_11094.py → VOLSPIKE_11094.md"""
import datetime as dt
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "VOLSPIKE_11094.md")
K = os.path.join(os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data"), "futu", "k1m")
SPLIT, L3, L12 = "2022-07-01", "2023-11-01", "2025-11-01"


def load(prefix):
    fs = [os.path.join(K, f"{prefix}_{y}.csv") for y in range(2018, 2027)]
    d = pd.concat([pd.read_csv(f, usecols=["time_hkt", "open", "high", "low", "close", "volume"]) for f in fs if os.path.exists(f)])
    d.index = pd.to_datetime(d.time_hkt) - pd.Timedelta(minutes=1)   # time_hkt＝完結時間 → 改做開始時間
    return d[~d.index.duplicated()].sort_index()


def daily_atr(m):
    tod = m.index.hour * 60 + m.index.minute; day = m[(tod >= 9 * 60 + 15) & (tod < 16 * 60 + 30)]
    g = day.groupby(day.index.date); D = pd.DataFrame({"h": g.high.max(), "l": g.low.min(), "c": g.close.last()}); pc = D.c.shift(1)
    D["atr"] = pd.concat([D.h - D.l, (D.h - pc).abs(), (D.l - pc).abs()], axis=1).max(axis=1).rolling(14).mean().shift(1)
    return D.atr


def run(m, mult, cost_fn):
    b = m.resample("5min", label="left", closed="left").agg({"open": "first", "close": "last", "volume": "sum"}).dropna()
    tod = b.index.hour * 60 + b.index.minute
    sess = ((tod >= 9 * 60 + 20) & (tod <= 11 * 60 + 55)) | ((tod >= 13 * 60 + 5) & (tod <= 16 * 60 + 15))
    b = b[sess].copy(); b["tod"] = b.index.hour * 60 + b.index.minute; b["d"] = b.index.date
    piv = b.pivot_table(index="d", columns="tod", values="volume"); med = piv.rolling(20, min_periods=20).median().shift(1)
    b["med"] = [med.at[d, t] if d in med.index and t in med.columns else np.nan for d, t in zip(b.d, b.tod)]
    atr = daily_atr(m); close1 = m.close
    tr, last = [], None
    for ts_, r in b.iterrows():
        if not np.isfinite(r.med) or r.med <= 0 or r.volume < mult * r.med or r.close == r.open:
            continue
        t_in = ts_ + pd.Timedelta(minutes=5)
        if last is not None and t_in - last < pd.Timedelta(minutes=30):
            continue
        tin_min = t_in.hour * 60 + t_in.minute; extra = 60 if tin_min <= 12 * 60 < tin_min + 30 else 0   # 跨午休：午市繼續計時
        t_out = t_in + pd.Timedelta(minutes=30 + extra)
        if t_out.hour * 60 + t_out.minute > 16 * 60 + 30 or t_out.date() != t_in.date():
            continue
        j = close1.index.searchsorted(t_out - pd.Timedelta(minutes=1), side="right") - 1
        if j < 0 or close1.index[j].date() != t_in.date():
            continue
        a = atr.get(ts_.date(), np.nan)
        if not np.isfinite(a) or a <= 0:
            continue
        s = np.sign(r.close - r.open); pts = (close1.iloc[j] - r.close) * s
        tr.append((ts_, (pts - cost_fn(r.close)) / a)); last = t_in
    return pd.Series(dict(tr)).sort_index()


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    m = load("m"); e = load("e")
    X = run(m, 5, lambda p: 2.0); A, B = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= L3], X[X.index >= L12]
    XE = run(e, 5, lambda p: 0.0002 * p); X4 = run(m, 4, lambda p: 2.0); X6 = run(m, 6, lambda p: 2.0)
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = A.mean() > 0 and B.mean() > 0 and B.mean() >= 0.8 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0
    c4 = XE.mean() > 0; c5 = X4.mean() > 0 and X6.mean() > 0; ok = c1 and c2 and c3 and c4 and c5
    pc = lambda v: f"{v:+.3f}R"  # noqa: E731
    out = ["# #11094：假設 R86 恒指期貨 5 分鐘成交量急增 → 30 分鐘延續", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HSImain 1 分鐘 {m.index[0]:%Y-%m}–{m.index[-1]:%Y-%m}；日市 5 分鐘 K；急增＝成交量 ≥ 同時段 20 日中位數 × 5；每筆扣 2 點；R＝點 ÷ 日線 ATR14；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**全期（倍數 5）**", X), ("前半（–2022-06）", A), ("後半（2022-07 起）", B), ("最近 3 年", l3), ("最近 12 個月", l12),
                   ("倍數 4", X4), ("倍數 6", X6), ("2800 盈富（倍數 5，扣 0.02%）", XE)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean()) if len(x) else '—'} | {ts(x):+.2f} | {100 * (x > 0).mean() if len(x) else 0:.0f}% | {x.sum():+.1f}R |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 2800：{'✓' if c4 else '✗'}；(5) 倍數 4／6：{'✓' if c5 else '✗'}",
            "- 按年：" + "、".join(f"{y} {g.sum():+.1f}R（{len(g)}）" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
