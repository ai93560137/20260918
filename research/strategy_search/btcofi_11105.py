"""[IDEAS #11105] 假設 R91：比特幣 15 分鐘主動買賣不平衡極端 → 之後 15 分鐘順方向。規格同門檻以 IDEAS 預先登記為準（11-18 10:23 UTC），只測一次。
數據：data.binance.vision 現貨 1 分鐘 K（每月 zip，只放本機 LOCAL_DATA_DIR/binance/，唔入 repo）。2025 起時間戳係微秒，統一轉毫秒。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/btcofi_11105.py → BTCOFI_11105.md"""
import datetime as dt
import glob
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "BTCOFI_11105.md")
D = os.path.join(os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data"), "binance")
SPLIT, L3, L12, END = "2023-01-01", "2023-11-01", "2025-11-01", "2026-11-01"


def load(sym):
    fs = sorted(glob.glob(os.path.join(D, f"{sym}-1m-*.zip"))); parts = []
    for f in fs:
        x = pd.read_csv(f, header=None, usecols=[0, 1, 4, 5, 9])
        if not str(x.iloc[0, 0]).isdigit():
            x = x.iloc[1:]
        x = x.astype(float); x.columns = ["t", "o", "c", "v", "tb"]
        x["t"] = np.where(x.t > 1e14, x.t // 1000, x.t); parts.append(x)
    d = pd.concat(parts).drop_duplicates("t").sort_values("t")
    d.index = pd.to_datetime(d.t.astype("int64"), unit="ms"); return d


def windows(d):
    g = d.resample("15min", label="left", closed="left")
    w = pd.DataFrame({"o": g.o.first(), "c": g.c.last(), "v": g.v.sum(), "s": (2 * d.tb - d.v).resample("15min").sum(), "n": g.o.count()})
    w = w[w.n >= 12]; w["I"] = w.s / w.v.replace(0, np.nan); return w


def sim(w, cost):
    I = w.I; hi = I.rolling(2880, min_periods=2000).quantile(0.9).shift(1); lo = I.rolling(2880, min_periods=2000).quantile(0.1).shift(1)
    nxt = w.c.shift(-1) / w.o.shift(-1) - 1; contiguous = (w.index.to_series().shift(-1) - w.index.to_series()) == pd.Timedelta(minutes=15)
    sig = pd.Series(0, index=w.index); sig[I >= hi] = 1; sig[I <= lo] = -1
    m = (sig != 0) & contiguous & nxt.notna()
    r = (sig[m] * nxt[m] - cost); return r[r.index < END]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    B = windows(load("BTCUSDT")); E = windows(load("ETHUSDT"))
    R = {c: sim(B, c) for c in (0.0005, 0.0003, 0.0008)}; X = R[0.0005]; XE = sim(E, 0.0005)
    A, Bh = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= L3], X[X.index >= L12]
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = np.sign(A.mean()) == np.sign(Bh.mean()) and Bh.mean() >= 0.5 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = XE.mean() > 0
    ok = c1 and c2 and c3 and c4; G = sim(B, 0.0)
    pc = lambda v: f"{100 * v:+.4f}%"  # noqa: E731
    out = ["# #11105：假設 R91 比特幣 15 分鐘主動買賣不平衡", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Binance 現貨 1 分鐘（本機，唔入 repo）{B.index[0]:%Y-%m}–{B.index[-1]:%Y-%m}；I ≥ 30 日第 90 百分位做多、≤ 第 10 做淡，下一個 15 分鐘；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**BTC 成本 0.05%（主判）**", X), ("成本 0.03%", R[0.0003]), ("成本 0.08%", R[0.0008]), ("未扣成本（參考）", G),
                   ("前半（2019–2022）", A), ("後半（2023 起）", Bh), ("最近 3 年", l3), ("最近 12 個月", l12), ("ETH（0.05%）", XE)):
        if len(x) == 0:
            continue
        out.append(f"| {lab} | {len(x):,} | {pc(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {100 * x.sum():+.1f}% |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) ETH：{'✓' if c4 else '✗'}",
            "- 按年（0.05%）：" + "、".join(f"{y} {100 * g.sum():+.1f}%（{len(g)}）" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
