"""[IDEAS #1726] 假設 H139：定盤前「順勢」——頭半段方向預唔預測到後半段（東京 9:55、倫敦 16:00）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/fixmom_1726.py → FIXMOM_1726.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM     # noqa: E402
import hkreopen_1658 as HR   # noqa: E402

OUT = os.path.join(HERE, "FIXMOM_1726.md"); COST = 0.00008; SPLIT = "2024-09-01"


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def legs(sym, tz, h0, m0, mid, end):
    t, c = FM.load(sym); days = pd.bdate_range("2022-09-01", "2026-10-30"); b = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=h0, minutes=m0)).tz_localize(tz).timestamp()) for d in days])
    p = [FM.px_at(t, c, b + k * 60) for k in (0, mid, end, end + 30)]; D = pd.DataFrame({"x": p[1] / p[0] - 1, "y": p[2] / p[1] - 1, "z": p[3] / p[2] - 1}, index=days).dropna(); return D[(D.x.abs() < 0.02) & (D.y.abs() < 0.02)]


def judge(D, lab, out):
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    b, tb, _ = HR.ols(D.x, D.y); act = D.x.abs() > D.x.abs().rolling(60).median().shift(1); pnl = (np.sign(D.x) * D.y)[act]; a, c = pnl[pnl.index < SPLIT], pnl[pnl.index >= SPLIT]; net = pnl - COST
    l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]; bz, tz_, _ = HR.ols(D.y, D.z)
    ok = b > 0 and tb >= 3.5 and pnl.mean() > 0 and ts(pnl) >= 3.5 and a.mean() > 0 and c.mean() > 0 and l3.sum() > 0 and l12.sum() > 0
    out += [f"### {lab}", "", f"- y 對 x 斜率 {b:+.3f}（White t {tb:+.2f}，{len(D)} 日）", f"- 策略：{len(pnl)} 日，每次 {bp(pnl.mean())} 點子（t {ts(pnl):+.2f}）；前半 {bp(a.mean())}、後半 {bp(c.mean())}；扣成本最近 3 年合計 {bp(l3.sum())}、最近 12 個月 {bp(l12.sum())}",
            f"- 定盤後 30 分鐘對 y 斜率（只報）：{bz:+.3f}（t {tz_:+.2f}）", f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]


def main():
    out = ["# #1726：假設 H139 定盤前順勢（東京 9:55、倫敦 16:00）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 M1；2022-09–2026-10；只讀研究", ""]
    judge(legs("USDJPY", "Asia/Tokyo", 9, 0, 30, 55), "東京 9:55（USDJPY：9:00→9:30 預測 9:30→9:55）", out)
    L = [legs(s, "Europe/London", 15, 0, 30, 60) for s in ("EURUSD", "GBPUSD", "AUDUSD", "USDCAD", "USDCHF", "USDJPY")]; P = pd.concat([d.assign(k=i) for i, d in enumerate(L)])
    judge(P.sort_index(), "倫敦 16:00（六對合併逐對逐日；t 未調整同日相關，偏樂觀）", out)
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
