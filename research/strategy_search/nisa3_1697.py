"""[IDEAS #1697] 假設 H110：新 NISA 第 2 營業日——用分鐘數據對準 9:55 東京定盤。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisa3_1697.py → NISA3_1697.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import data_cache as DC   # noqa: E402
import fund_1470 as F3    # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "NISA3_1697.md")
COST = 0.00008


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 6 and x.std() > 0 else float("nan")


def welch(a, b):
    a, b = a.dropna(), b.dropna(); return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    parts = [DC.get(f"mt5x/USDJPY_m1_{y}.npz") for y in ("2022", "2023", "2024", "2025", "2026p")]; t = np.concatenate([p["t"] for p in parts if p is not None]); c = np.concatenate([p["c"] for p in parts if p is not None])
    nk = PM.series("^N225"); bd = nk.index[(nk.index >= "2022-09-01") & (nk.index <= "2026-10-31")]; rank = pd.Series(bd, index=bd).groupby(bd.to_period("M")).cumcount() + 1; rows = []
    for d in bd:
        t9 = int(pd.Timestamp(d).tz_localize("Asia/Tokyo").timestamp()) + 9 * 3600; px = [F3.close_px(t, c, t9 + k * 60) for k in (-60, 0, 55, 90)]
        if all(v is not None for v in px):
            rows.append((d, rank[d], px[1] / px[0] - 1, px[2] / px[1] - 1, px[3] / px[2] - 1))
    Z = pd.DataFrame(rows, columns=["d", "k", "pre", "A", "B"]).set_index("d"); new = Z.index >= "2024-01-01"
    out = ["# #1697：假設 H110 新 NISA 第 2 營業日——分鐘數據對準 9:55 東京定盤", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 USDJPY M1，{Z.index[0]:%Y-%m}–{Z.index[-1]:%Y-%m}，{len(Z)} 個日本營業日；A＝9:00→9:55；B＝9:55→10:30；單位：點子；只讀研究", "",
           "| 期間 | 營業日 | 次數 | 8:00→9:00 | A：9:00→9:55（t） | 為正 | B：9:55→10:30（t） |", "|---|---|---|---|---|---|---|"]
    for lab, m in (("2022-09–2023", ~new), ("2024-01 起", new)):
        for k in (1, 2, 3):
            q = Z[m & (Z.k == k)]; out.append(f"| {lab} | 第 {k} 個 | {len(q)} | {bp(q.pre.mean())} | {bp(q.A.mean())}（{ts(q.A):+.2f}） | {100 * (q.A > 0).mean():.0f}% | {bp(q.B.mean())}（{ts(q.B):+.2f}） |")
        q = Z[m & (Z.k > 3)]; out.append(f"| {lab} | 其他 | {len(q)} | {bp(q.pre.mean())} | {bp(q.A.mean())}（{ts(q.A):+.2f}） | {100 * (q.A > 0).mean():.0f}% | {bp(q.B.mean())}（{ts(q.B):+.2f}） |")
    a = Z[new & (Z.k == 2)]; oth = Z[new & (Z.k != 2)]; y24, y25 = a[a.index < "2025"].A, a[a.index >= "2025"].A
    sup = a.A.mean() > 0 and ts(a.A) >= 3 and welch(a.A, oth.A) >= 2.5 and y24.mean() > 0 and y25.mean() > 0; fix = a.B.mean() <= 0.5 * a.A.mean(); mon = sup and ts(a.A - COST) >= 2.5
    out += ["", f"- 2024 起第 2 營業日 A {bp(a.A.mean())}（t {ts(a.A):+.2f}，{len(a)} 次）；2024 年 {bp(y24.mean())}、2025–2026 {bp(y25.mean())}；對比其他營業日 Welch t {welch(a.A, oth.A):+.2f}；扣成本 t {ts(a.A - COST):+.2f}",
            f"- 支持 {'✓' if sup else '✗'}；定盤特徵 {'✓' if fix else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（樣本細，只出影子提案）' if mon else ('❌ 證偽' if a.A.mean() <= 0 else '❌ 未過門檻')}**",
            "- 逐次 A（點子）：" + "、".join(f"{d_:%y-%m} {1e4 * v:+.0f}" for d_, v in a.A.items()), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
