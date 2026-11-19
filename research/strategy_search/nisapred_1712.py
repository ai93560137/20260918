"""[IDEAS #1712] 假設 H125：用「預測申購額」揀日子——東京定盤前做多 USDJPY 嘅擴展版。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisapred_1712.py → NISAPRED_1712.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM     # noqa: E402
import nisaflow_1710 as NF   # noqa: E402

OUT = os.path.join(HERE, "NISAPRED_1712.md")
COST, THR = 0.00008, 300.0


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 6 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    F = pd.DataFrame({n: NF.flow(fn) for n, fn in NF.FUNDS.items()}).dropna().sum(axis=1); F = F[(F.index >= "2023-12-25") & (F.index <= "2026-10-31")]; days = F.index; per = days.to_period("M"); rank = pd.Series(days, index=days).groupby(per).cumcount() + 1
    t, c = FM.load("USDJPY"); f = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=9)).tz_localize("Asia/Tokyo").timestamp()) for d in days]); A = pd.Series(FM.px_at(t, c, f + 3300) / FM.px_at(t, c, f) - 1, index=days)
    J = pd.DataFrame({"A": A, "Fn": F.shift(-1), "k": rank, "m": per}).dropna(); J = J[J.index >= "2024-01-01"]
    tab = J.pivot_table(index="m", columns="k", values="Fn", aggfunc="first"); pred = tab.shift(1).rolling(6, min_periods=6).mean()     # 只用之前 6 個月
    J["P"] = [pred.loc[m, k] if (m in pred.index and k in pred.columns) else np.nan for m, k in zip(J.m, J.k)]; T = J[(J.P >= THR) & (J.index >= "2024-07-01")]
    out = ["# #1712：假設 H125 用「預測申購額」揀日子——東京 9:00→9:55 做多 USDJPY", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；預測＝過去 6 個月同一個營業日嘅翌日入帳申購額平均；交易日＝預測 ≥ {THR:.0f} 億日圓；2024-07–2026-10；單位：點子；只讀研究", "",
           "| 組別 | 次數 | A 平均（t） | 為正 | 扣成本（t） | 實際申購額平均（億） |", "|---|---|---|---|---|---|"]
    def row(lab, q):
        out.append(f"| {lab} | {len(q)} | {bp(q.A.mean())}（{ts(q.A):+.2f}） | {100 * (q.A > 0).mean():.0f}% | {bp(q.A.mean() - COST)}（{ts(q.A - COST):+.2f}） | {q.Fn.mean():,.0f} |")
    row("**全部交易日**", T); row("第 2 營業日", T[T.k == 2]); row("**剔走第 2 營業日**", T[T.k != 2])
    for k, g in T[T.k != 2].groupby("k"):
        row(f"　其中第 {int(k)} 個營業日", g)
    for y, g in T.groupby(T.index.year):
        row(f"{y} 年", g)
    row("對照：2024-07 起其他日子", J[(J.index >= "2024-07-01") & ~(J.P >= THR)])
    x = T[T.k != 2]; y26 = T[T.index.year == 2026]; sup = T.A.mean() > 0 and ts(T.A) >= 3 and x.A.mean() > 0 and ts(x.A) >= 2 and y26.A.mean() > 0; mon = sup and ts(T.A - COST) >= 2.5; n = T.A - COST; yrs = (T.index[-1] - T.index[0]).days / 365.25
    out += ["", f"- 每年約 {len(T) / yrs:.0f} 次；扣成本每次 {bp(n.mean())}、年化 Sharpe {n.mean() / n.std() * np.sqrt(len(T) / yrs):.2f}；冇槓桿年化 {100 * n.sum() / yrs:+.2f}%", f"- 支持 {'✓' if sup else '✗'}；賺錢 {'✓' if mon else '✗'}",
            f"- 判決：**{'✅ 擴展版過關（只出影子提案）' if mon else ('❌ 擴展冇用——有效嘅只係第 2 營業日' if x.A.mean() <= 0 or ts(x.A) < 1 else '❌ 未過門檻')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
