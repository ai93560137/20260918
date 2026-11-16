"""[IDEAS #1733] 假設 H145：港股開市裂口之後，頭半個鐘延續定回補。規格同門檻以 IDEAS 預先登記為準（11-16 UTC）。
用法：HK_K1M_DIR=<快取> python3 research/strategy_search/hkgap_1733.py → HKGAP_1733.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402
import hksolo_1723 as HS     # noqa: E402

OUT = os.path.join(HERE, "HKGAP_1733.md"); COST = 0.00015; SPLIT = "2022-11-01"


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    H, E = HS.load("HSI"), HS.load("2800"); H = H[(H.index >= "2018-11-12") & (H.index <= "2026-10-31")]; E = E.reindex(H.index); sh = HR.yahoo_ohlcv("000001.SS")
    cl = H["16:00"].fillna(H["12:00"]); ecl = E["16:00"].fillna(E["12:00"])
    D = pd.DataFrame({"G": H["09:30"] / cl.shift(1) - 1, "y": H["10:00"] / H["09:30"] - 1, "y2": H["12:00"] / H["09:30"] - 1, "Ge": E["09:30"] / ecl.shift(1) - 1, "ye": E["10:00"] / E["09:30"] - 1})
    D = D[D.index.isin(sh.index)].dropna(subset=["G", "y"]); D = D[D.G.abs() < 0.08]; a, c = D[D.index < SPLIT], D[D.index >= SPLIT]
    (b, t, _), (b1, t1, _), (b2, t2, _), (bm, tm, _), (be, te, _) = HR.ols(D.G, D.y), HR.ols(a.G, a.y), HR.ols(c.G, c.y), HR.ols(D.G, D.y2), HR.ols(D.Ge.dropna(), D.ye[D.Ge.notna()])
    sg = np.sign(b1); act = D.G.abs() > D.G.abs().rolling(250, min_periods=120).median().shift(1); pnl = (sg * np.sign(D.G) * D.y)[act]; net = pnl - COST; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    ok = abs(t) >= 3.5 and np.sign(b1) == np.sign(b2) and abs(b2) >= 0.75 * abs(b1) and pnl.mean() > 0 and ts(pnl) >= 3.5 and l3.sum() > 0 and l12.sum() > 0
    out = ["# #1733：假設 H145 港股開市裂口之後頭半個鐘", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；恒指 1 分鐘 K；2018-11–2026-10 兩地都開市 {len(D)} 日；G＝上日收市→09:30，y＝09:30→10:00；只讀研究", "",
           f"- y 對 G 斜率：全期 {b:+.4f}（White t {t:+.2f}）；前半 {b1:+.4f}（{t1:+.2f}）；後半 {b2:+.4f}（{t2:+.2f}）", f"- 09:30→12:00 對 G（只報）：{bm:+.4f}（t {tm:+.2f}）；盈富真實價 09:30→10:00 對裂口（只報）：{be:+.4f}（t {te:+.2f}）",
           f"- 策略（裂口大過中位數先做，方向＝{'順裂口' if sg > 0 else '逆裂口'}）：{len(pnl)} 日，每次 {bp(pnl.mean())} 點子（t {ts(pnl):+.2f}）；扣 1.5 點子後最近 3 年合計 {bp(l3.sum())}、最近 12 個月 {bp(l12.sum())}",
           "- 按年每次平均：" + "、".join(f"{k} {bp(v)}" for k, v in pnl.groupby(pnl.index.year).mean().items()), f"- 判決：**{'✅ 合格（仲要期貨數據驗證）' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
