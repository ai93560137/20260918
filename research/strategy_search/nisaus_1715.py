"""[IDEAS #1715] 假設 H128：新 NISA 嘅美股一面——日本每月第 1 個營業日嗰晚美股收市前 30 分鐘。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisaus_1715.py → NISAUS_1715.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "xau"))
import fixmin_1700 as FM   # noqa: E402
import premia_1453 as PM   # noqa: E402
import trend_nisafix as NX  # noqa: E402

OUT = os.path.join(HERE, "NISAUS_1715.md"); COST = 0.00015


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    t, c = FM.load("NAS100"); us = PM.series("^GSPC").index; us = us[(us >= "2022-09-01") & (us <= "2026-10-31")]
    at = lambda hh, mm: np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=hh, minutes=mm)).tz_localize("America/New_York").timestamp()) for d in us])  # noqa: E731
    p = {k: FM.px_at(t, c, at(*v)) for k, v in {"1530": (15, 30), "1550": (15, 50), "1600": (16, 0), "1630": (16, 30)}.items()}
    R = pd.DataFrame({"main": p["1600"] / p["1530"] - 1, "last10": p["1600"] / p["1550"] - 1, "after": p["1630"] / p["1600"] - 1}, index=us).dropna(subset=["main"]); R = R[R.main.abs() < 0.03]
    b1 = {pd.Timestamp(NX.trade_day(y, m, 1)) for y in range(2022, 2027) for m in range(1, 13)}; is1 = R.index.isin(b1); new = R.index >= "2024-01-01"
    a, o, ctl = R.main[is1 & new], R.main[~is1 & new], R.main[is1 & ~new]; ex = a - o.mean(); net = a - COST; l12 = net[net.index >= "2025-11-01"]
    ok = a.mean() > 0 and ts(a) >= 3.0 and ts(ex) >= 2.5 and abs(ts(ctl)) < 2 and net.mean() > 0 and l12.mean() > 0
    out = ["# #1715：假設 H128 新 NISA 嘅美股一面——日本第 1 營業日嗰晚美股收市前 30 分鐘", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；NAS100 券商 M1；紐約時間；單位：點子；只讀研究", "",
           "| 窗 | 2024 起 第 1 營業日（t，次數） | 2024 起 其他日子（次數） | 2022-09–2023 第 1 營業日（t，次數） |", "|---|---|---|---|"]
    for k, lab in (("main", "**15:30→16:00（主窗）**"), ("last10", "15:50→16:00"), ("after", "16:00→16:30（回吐？）")):
        x = R[k]; out.append(f"| {lab} | {bp(x[is1 & new].mean())}（{ts(x[is1 & new]):+.2f}，{int(x[is1 & new].count())}） | {bp(x[~is1 & new].mean())}（{int(x[~is1 & new].count())}） | {bp(x[is1 & ~new].mean())}（{ts(x[is1 & ~new]):+.2f}，{int(x[is1 & ~new].count())}） |")
    out += ["", f"- 主窗減其他日子平均：{bp(ex.mean())}（t {ts(ex):+.2f}）；扣成本 {1e4 * COST:.1f} 點子後 2024 起 {bp(net.mean())}、最近 12 個月 {bp(l12.mean())}（{len(l12)} 次）",
            f"- 按年（主窗）：" + "、".join(f"{y} {bp(g.mean())}（{len(g)}）" for y, g in a.groupby(a.index.year)), f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
