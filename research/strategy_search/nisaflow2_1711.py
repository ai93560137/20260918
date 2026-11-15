"""[IDEAS #1711] 假設 H124：新 NISA——每日口徑申購額 → 東京定盤前升幅。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisaflow2_1711.py → NISAFLOW2_1711.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM     # noqa: E402
import hkreopen_1658 as HR   # noqa: E402
import nisaflow_1710 as NF   # noqa: E402

OUT = os.path.join(HERE, "NISAFLOW2_1711.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    F = pd.DataFrame({n: NF.flow(fn) for n, fn in NF.FUNDS.items()}).dropna().sum(axis=1); F = F[(F.index >= "2023-12-25") & (F.index <= "2026-10-31")]; days = F.index; rank = pd.Series(days, index=days).groupby(days.to_period("M")).cumcount() + 1
    t, c = FM.load("USDJPY"); f = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=9)).tz_localize("Asia/Tokyo").timestamp()) for d in days]); A = pd.Series(FM.px_at(t, c, f + 3300) / FM.px_at(t, c, f) - 1, index=days)
    J = pd.DataFrame({"A": A, "Fn": F.shift(-1), "k": rank}).dropna(); J = J[J.index >= "2024-01-01"]; X = J[J.k != 2]; b, tt, _ = HR.ols(X.Fn / 1e3, X.A * 1e4); ba, ta, _ = HR.ols(J.Fn / 1e3, J.A * 1e4); thr = X.Fn.quantile(0.95); top = X[X.Fn >= thr]
    out = ["# #1711：假設 H124 新 NISA——每日口徑：翌日入帳申購額 → 當日東京 9:00→9:55 USDJPY", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；2024-01–2026-10，{len(J)} 個營業日；F＝兩隻基金翌營業日入帳嘅淨申購額；單位：點子／千億日圓；只讀研究", "",
           f"- 全部日子：斜率 {ba:+.2f}（White t {ta:+.2f}）", f"- **剔走每月第 2 個營業日**（{len(X)} 日）：斜率 {b:+.2f}（White t {tt:+.2f}）",
           f"- 剔走第 2 營業日後，申購額最高 5%（≥ {thr:,.0f} 億，{len(top)} 日）：A 平均 {bp(top.A.mean())}（t {ts(top.A):+.2f}）；其中以每月第幾個營業日計：" + "、".join(f"第 {int(k)} 個×{n}" for k, n in top.k.value_counts().sort_index().items()),
           "", "| 翌日入帳申購額分組（剔走第 2 營業日） | 日數 | 申購額平均（億） | A 平均（t） |", "|---|---|---|---|"]
    q = pd.qcut(X.Fn, 5, labels=["最低", "低", "中", "高", "最高"])
    for lab, g in X.groupby(q, observed=True):
        out.append(f"| {lab} | {len(g)} | {g.Fn.mean():,.0f} | {bp(g.A.mean())}（{ts(g.A):+.2f}） |")
    b2 = J[J.k == 2]; out += [f"| （對照）第 2 營業日 | {len(b2)} | {b2.Fn.mean():,.0f} | {bp(b2.A.mean())}（{ts(b2.A):+.2f}） |", ""]
    yes = b > 0 and tt >= 2; no = tt < 1 and abs(ts(top.A)) < 1.5
    out += [f"- 判決：**{'✅ 因果成立（其他日子都有劑量）' if yes else ('❌ 因果唔成立——第 2 營業日嘅升幅唔係（或者唔只係）申購額造成' if no else '未能判斷')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
