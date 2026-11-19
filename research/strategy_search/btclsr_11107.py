"""[IDEAS #11107] 假設 R93：比特幣永續散戶多空帳戶比率極端 → 之後 24 小時反向。規格同門檻以 IDEAS 預先登記為準（11-18 15:43 UTC），只測一次。
數據（本機，唔入 repo）：LOCAL_DATA_DIR/binance_m/<SYM>_lsr.csv（每日最後一個 count_long_short_ratio，日期＝該日；用作翌日 00:00 UTC 訊號）；
價格＝LOCAL_DATA_DIR/binance/<SYM>-1m-*.zip（現貨 1 分鐘，btcofi_11105.load）。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/btclsr_11107.py → BTCLSR_11107.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import btcofi_11105 as BO   # noqa: E402

OUT = os.path.join(HERE, "BTCLSR_11107.md")
M = os.path.join(os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data"), "binance_m")
L3, L12, COST, SWAP = "2023-11-01", "2025-11-01", 0.0005, 0.0005


def run(sym):
    r = pd.read_csv(os.path.join(M, f"{sym}_lsr.csv"), names=["d", "v"], header=None); r["v"] = pd.to_numeric(r.v, errors="coerce"); r = r.dropna()
    s = pd.Series(r.v.values, index=pd.to_datetime(r.d) + pd.Timedelta(days=1)).sort_index()   # 該日最後一個值 → 翌日 00:00 用
    z = (s - s.rolling(30).mean().shift(1)) / s.rolling(30).std().shift(1)
    px = BO.load(sym).c; tr = []
    for t0, zz in z.dropna().items():
        if abs(zz) < 1.5:
            continue
        a, b = px.asof(t0), px.asof(t0 + pd.Timedelta(days=1))
        if t0 + pd.Timedelta(days=1) > px.index[-1] or not (np.isfinite(a) and np.isfinite(b)):
            continue
        sd = -1 if zz > 0 else 1; tr.append((t0, sd * (b / a - 1) - COST - SWAP))
    return pd.Series(dict(tr)).sort_index(), s


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 else float("nan")


def main():
    X, s = run("BTCUSDT"); XE, _ = run("ETHUSDT"); h = len(X) // 2; A, B = X.iloc[:h], X.iloc[h:]; l3, l12 = X[X.index >= L3], X[X.index >= L12]
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = np.sign(A.mean()) == np.sign(B.mean()) and B.mean() >= 0.5 * A.mean(); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = XE.mean() > 0
    ok = c1 and c2 and c3 and c4
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    out = ["# #11107：假設 R93 比特幣散戶多空帳戶比率極端 → 反向", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Binance 期貨 metrics 比率 {s.index[0]:%Y-%m-%d}–{s.index[-1]:%Y-%m-%d}（本機）；z ≥ 1.5 做淡、≤ −1.5 做多，00:00 UTC 起持 24 小時；扣 0.05%＋過夜 0.05%；只讀研究，只測一次", "",
           "| 組 | 筆數 | 每筆淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**BTC**", X), ("前半（按筆數）", A), ("後半", B), ("最近 3 年", l3), ("最近 12 個月", l12), ("ETH", XE)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean()) if len(x) else '—'} | {ts(x):+.2f} | {100 * (x > 0).mean() if len(x) else 0:.0f}% | {pc(x.sum())} |")
    out += ["", f"- (1) t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) ETH：{'✓' if c4 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
