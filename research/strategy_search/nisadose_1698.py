"""[IDEAS #1698] 假設 H111：新 NISA 定盤效應嘅劑量檢驗。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
數據：日本財務省「投資家部門別對外證券投資（股票及投資基金份額）」每月 CSV（research/macro_data/mof_monthb2_equity_by_investor.csv）。
用法：python3 research/strategy_search/nisadose_1698.py → NISADOSE_1698.md"""
import csv
import datetime as dt
import io
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import data_cache as DC      # noqa: E402
import fund_1470 as F3       # noqa: E402
import hkreopen_1658 as HR   # noqa: E402
import premia_1453 as PM     # noqa: E402

OUT = os.path.join(HERE, "NISADOSE_1698.md")
MON = {m: i + 1 for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"))}


def flows():
    txt = open(os.path.join(HERE, "..", "macro_data", "mof_monthb2_equity_by_investor.csv"), "rb").read().decode("cp932", errors="ignore"); yr = None; out = {}
    for r in csv.reader(io.StringIO(txt)):
        if len(r) > 50 and r[2] in MON:
            if r[0][:4].isdigit():
                yr = int(r[0][:4])
            try:
                out[pd.Period(f"{yr}-{MON[r[2]]:02d}", "M")] = float(r[50].replace(",", ""))
            except ValueError:
                pass
    return pd.Series(out).sort_index()


def b2():
    parts = [DC.get(f"mt5x/USDJPY_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]; t = np.concatenate([p["t"] for p in parts if p is not None]); c = np.concatenate([p["c"] for p in parts if p is not None])
    nk = PM.series("^N225"); bd = nk.index[(nk.index >= "2022-09-01") & (nk.index <= "2026-10-31")]; rank = pd.Series(bd, index=bd).groupby(bd.to_period("M")).cumcount() + 1; out = {}
    for d in bd[rank.values == 2]:
        t9 = int(pd.Timestamp(d).tz_localize("Asia/Tokyo").timestamp()) + 9 * 3600; a, b = F3.close_px(t, c, t9), F3.close_px(t, c, t9 + 55 * 60)
        if a and b:
            out[d.to_period("M")] = b / a - 1
    return pd.Series(out)


def main():
    F = flows(); A = b2(); J = pd.DataFrame({"F": F, "A": A, "Fprev": F.shift(1)}).dropna(); N = J[J.index >= "2024-01"]; ts = lambda x: float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))  # noqa: E731
    b, t, a0 = HR.ols(N.F / 1e4, N.A * 1e4); bp_, tp, _ = HR.ols(N.Fprev / 1e4, N.A * 1e4); rho = float(N.F.rank().corr(N.A.rank())); hi = N.F >= N.F.median()
    out = ["# #1698：假設 H111 新 NISA 定盤效應嘅劑量檢驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；F＝財務省每月「投資信託委託公司等」淨買入外國股票及投資基金份額（億日圓）；A＝當月第 2 個日本營業日東京 9:00→9:55 USDJPY 回報（點子）；2024-01 起 {len(N)} 個月；只讀研究", "",
           "| 年 | 每月 F 平均（億日圓） | 第 2 營業日 A 平均（點子） | 月數 |", "|---|---|---|---|"]
    for y, g in J.groupby(J.index.year):
        out.append(f"| {y} | {g.F.mean():,.0f} | {1e4 * g.A.mean():+.2f} | {len(g)} |")
    y26 = N[N.index.year == 2026].F.mean(); y2425 = N[N.index.year < 2026].F.mean()
    out += ["", f"- 斜率（A 對當月 F，每 1 萬億日圓）：{b:+.2f} 點子（White t {t:+.2f}）；Spearman 相關 {rho:+.2f}", f"- 用上月 F（事前可知）：{bp_:+.2f} 點子（t {tp:+.2f}）",
            f"- F 高過中位數嘅月份 A 平均 {1e4 * N.A[hi].mean():+.2f}（{int(hi.sum())} 個月）；低過中位數 {1e4 * N.A[~hi].mean():+.2f}（{int((~hi).sum())} 個月）", f"- 2026 年 F 平均 {y26:,.0f} 對 2024–2025 {y2425:,.0f} → 解釋 2026 轉弱 {'✓' if y26 < y2425 else '✗'}",
            f"- 支持劑量 {'✓' if (b > 0 and t >= 2 and rho > 0.3) else '✗'}", f"- 判決：**{'✅ 有劑量關係' if (b > 0 and t >= 2 and rho > 0.3) else '❌ 冇劑量證據'}**",
            "- 逐月（F 億日圓／A 點子）：" + "、".join(f"{p} {r.F:,.0f}／{1e4 * r.A:+.0f}" for p, r in N.iterrows()), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
