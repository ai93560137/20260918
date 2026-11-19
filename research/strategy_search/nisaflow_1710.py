"""[IDEAS #1710] 假設 H123：新 NISA——用兩隻最大基金嘅每日申購額做劑量檢驗。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
數據：日本投資信託協會基金資料庫每日 CSV（research/macro_data/toushin_emaxis_slim_*.csv）。
用法：python3 research/strategy_search/nisaflow_1710.py → NISAFLOW_1710.md"""
import datetime as dt
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402
import nisadose_1698 as ND   # noqa: E402

OUT = os.path.join(HERE, "NISAFLOW_1710.md")
FUNDS = {"全世界股票": "toushin_emaxis_slim_allcountry.csv", "S&P500": "toushin_emaxis_slim_sp500.csv"}


def flow(fn):
    rows = []
    for ln in open(os.path.join(HERE, "..", "macro_data", fn), "rb").read().decode("cp932", errors="ignore").split("\n")[1:]:
        m = re.match(r"(\d{4})年(\d{2})月(\d{2})日,(\d+),(\d+)", ln)
        if m:
            rows.append((pd.Timestamp(int(m.group(1)), int(m.group(2)), int(m.group(3))), float(m.group(4)), float(m.group(5)) / 100.0))   # 淨資產：百萬日圓 → 億日圓
    d = pd.DataFrame(rows, columns=["d", "nav", "aum"]).set_index("d"); return (d.aum - d.aum.shift(1) * d.nav / d.nav.shift(1)).dropna()


def main():
    F = pd.DataFrame({n: flow(fn) for n, fn in FUNDS.items()}).dropna(); F["tot"] = F.sum(axis=1); F = F[(F.index >= "2022-09-01") & (F.index <= "2026-10-31")]; rank = pd.Series(F.index, index=F.index).groupby(F.index.to_period("M")).cumcount() + 1; new = F.index >= "2024-01-01"
    out = ["# #1710：假設 H123 新 NISA——兩隻最大基金嘅每日淨申購額", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；eMAXIS Slim 全世界股票＋S&P500；每日淨申購＝當日淨資產 − 上日淨資產 ×（當日基準價 ÷ 上日基準價）；單位：億日圓；營業日＝基金有基準價嘅日子；只讀研究", "",
           "| 每月第幾個營業日 | 2022-09–2023 平均 | 2024 起平均 | 2024 起中位數 | 2024 年 | 2025 年 | 2026 年 |", "|---|---|---|---|---|---|---|"]
    for k in (1, 2, 3, 4, 5, 6, 7, 8):
        x = F.tot[rank == k]; out.append(f"| 第 {k} 個 | {x[~new[rank == k]].mean():,.0f} | {x[new[rank == k]].mean():,.0f} | {x[new[rank == k]].median():,.0f} | " + " | ".join(f"{x[x.index.year == y].mean():,.0f}" for y in (2024, 2025, 2026)) + " |")
    oth = F.tot[(rank > 8) & new]; out.append(f"| 第 9 個及之後 | {F.tot[(rank > 8) & ~new].mean():,.0f} | {oth.mean():,.0f} | {oth.median():,.0f} | " + " | ".join(f"{oth[oth.index.year == y].mean():,.0f}" for y in (2024, 2025, 2026)) + " |")
    A = ND.b2(); res = {}
    for k in (2, 3):
        f2 = F.tot[rank == k]; f2.index = f2.index.to_period("M"); J = pd.DataFrame({"F": f2, "A": A}).dropna(); J = J[J.index >= "2024-01"]; b, t, _ = HR.ols(J.F / 1e3, J.A * 1e4); rho = float(J.F.rank().corr(J.A.rank())); res[k] = (J, b, t, rho)
    J, b, t, rho = res[2]; others = F.tot[new & (rank != 2)].mean(); conc = J.F.mean() >= 3 * others; y26 = J[J.index.year == 2026].F.mean(); y2425 = J[J.index.year < 2026].F.mean(); dose = b > 0 and t >= 2 and rho > 0.3
    out += ["", f"- **集中**：2024 起第 2 營業日平均 {J.F.mean():,.0f} 億，其他營業日平均 {others:,.0f} 億，比例 {J.F.mean() / others:.1f} 倍 → {'✓' if conc else '✗'}",
            f"- **劑量（第 2 營業日申購額）**：A 對 F2 斜率（每 1,000 億日圓）{b:+.2f} 點子（White t {t:+.2f}），Spearman {rho:+.2f} → {'✓' if dose else '✗'}",
            f"- 劑量（用第 3 營業日申購額，描述）：斜率 {res[3][1]:+.2f}（t {res[3][2]:+.2f}），Spearman {res[3][3]:+.2f}",
            f"- **解釋 2026**：2026 年 F2 平均 {y26:,.0f} 億 對 2024–2025 {y2425:,.0f} 億 → {'✓' if y26 < y2425 else '✗'}",
            f"- 判決：**{'✅ 集中＋劑量都支持' if (conc and dose) else ('部分支持（集中 ✓、劑量 ✗）' if conc else ('部分支持（劑量 ✓、集中 ✗）' if dose else '❌ 唔支持'))}**",
            "- 逐月（F2 億日圓／A 點子）：" + "、".join(f"{p} {r.F:,.0f}／{1e4 * r.A:+.0f}" for p, r in J.iterrows()), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
