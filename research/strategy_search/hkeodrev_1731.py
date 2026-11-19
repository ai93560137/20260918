"""[IDEAS #1731] 假設 H143：港股「收市價壓力 → 隔夜回吐」。規格同門檻以 IDEAS 預先登記為準（11-16 UTC）。
用法：HK_K1M_DIR=<快取> python3 research/strategy_search/hkeodrev_1731.py → HKEODREV_1731.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402
import hksolo_1723 as HS     # noqa: E402

OUT = os.path.join(HERE, "HKEODREV_1731.md"); COST = 0.00015; SPLIT = "2022-11-01"


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def reg(D, ycol):
    X = np.column_stack([np.ones(len(D)), D[ycol], D.day]); b = np.linalg.lstsq(X, D.O.values, rcond=None)[0]; e = D.O.values - X @ b
    XtXi = np.linalg.inv(X.T @ X); V = XtXi @ (X.T * e ** 2) @ X @ XtXi; return b[1], b[1] / np.sqrt(V[1, 1])


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    H0, E0 = HS.load("HSI"), HS.load("2800"); H0 = H0[(H0.index >= "2018-11-12") & (H0.index <= "2026-10-31")]; E0 = E0.reindex(H0.index); sh = HR.yahoo_ohlcv("000001.SS")
    D = pd.DataFrame({"y": H0["16:00"] / H0["15:55"] - 1, "y30": H0["16:00"] / H0["15:30"] - 1, "day": H0["15:55"] / H0["09:30"] - 1, "O": H0["09:30"].shift(-1) / H0["16:00"] - 1,
                      "ye": E0["16:00"] / E0["15:55"] - 1, "Oe": E0["09:30"].shift(-1) / E0["16:00"] - 1}); D = D[D.index.isin(sh.index)].dropna(subset=["y", "day", "O"]); D = D[D.O.abs() < 0.08]
    a, c = D[D.index < SPLIT], D[D.index >= SPLIT]; (b, t), (b1, t1), (b2, t2), (b30, t30) = reg(D, "y"), reg(a, "y"), reg(c, "y"), reg(D, "y30")
    thr = D.y.abs().rolling(250, min_periods=120).quantile(0.7).shift(1); act = D.y.abs() >= thr; pnl = (-np.sign(D.y) * D.O)[act]; net = pnl - COST; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    pe = (-np.sign(D.ye) * D.Oe)[D.ye.abs() >= D.ye.abs().rolling(250, min_periods=120).quantile(0.7).shift(1)].dropna()
    ok = b < 0 and t <= -3 and b1 < 0 and b2 < 0 and pnl.mean() > 0 and ts(pnl) >= 3 and l3.sum() > 0 and l12.sum() > 0
    out = ["# #1731：假設 H143 港股「收市價壓力 → 隔夜回吐」", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；恒指 1 分鐘 K；2018-11–2026-10 兩地都開市 {len(D)} 日；y＝15:55→收市，O＝收市→翌日 09:30；只讀研究", "",
           f"- 隔夜回報對 y 嘅系數（控制當日回報）：全期 {b:+.3f}（White t {t:+.2f}）；前半 {b1:+.3f}（{t1:+.2f}）；後半 {b2:+.3f}（{t2:+.2f}）", f"- 用 15:30→收市做 y（只報）：{b30:+.3f}（t {t30:+.2f}）",
           f"- 策略（y 絕對值最高三成、反向、收市入翌日 09:30 出；恒指口徑）：{len(pnl)} 日，每次 {bp(pnl.mean())} 點子（t {ts(pnl):+.2f}）；扣 1.5 點子後最近 3 年合計 {bp(l3.sum())}、最近 12 個月 {bp(l12.sum())}",
           "- 按年每次平均：" + "、".join(f"{k} {bp(v)}" for k, v in pnl.groupby(pnl.index.year).mean().items()), f"- 盈富真實價口徑（只報，未扣成本）：{len(pe)} 日，每次 {bp(pe.mean())}（t {ts(pe):+.2f}）",
           f"- 判決：**{'✅ 合格（仲要期貨數據驗證可唔可以交易）' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
