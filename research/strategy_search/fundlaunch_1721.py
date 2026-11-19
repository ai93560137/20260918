"""[IDEAS #1721] 假設 H134：日本大型新基金「設定日」→ 東京定盤前 USDJPY。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
事件表：research/macro_data/toushin_fund_launches_2016.csv（日本投資信託協會基金資料庫；只有而家仲存在嘅基金）。
用法：python3 research/strategy_search/fundlaunch_1721.py → FUNDLAUNCH_1721.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "xau"))
import fixmin_1700 as FM     # noqa: E402
import hkreopen_1658 as HR   # noqa: E402
import localfix_1587 as LF   # noqa: E402
import trend_nisafix as NX   # noqa: E402

OUT = os.path.join(HERE, "FUNDLAUNCH_1721.md"); COST = 0.00008


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    E = pd.read_csv(os.path.join(HERE, "..", "macro_data", "toushin_fund_launches_2016.csv"), parse_dates=["first_date"]); E = E[(E.first_date >= "2016-01-01") & (E.first_date <= "2026-10-31")]
    jb = pd.DatetimeIndex(sorted(pd.Timestamp(d) for y in range(2016, 2027) for m in range(1, 13) for d in NX.business_days(y, m))); b2 = {pd.Timestamp(NX.trade_day(y, m)) for y in range(2016, 2027) for m in range(1, 13)}
    h = LF.win("USDJPY", "Asia/Tokyo", (9,)); t, c = FM.load("USDJPY"); base = np.array([int(pd.Timestamp(d).tz_localize("Asia/Tokyo").timestamp()) for d in jb]); m1 = pd.Series(FM.px_at(t, c, base + 595 * 60) / FM.px_at(t, c, base + 540 * 60) - 1, index=jb).dropna()
    nxt = lambda d: jb[jb.searchsorted(d, side="right")] if jb.searchsorted(d, side="right") < len(jb) else pd.NaT  # noqa: E731
    out = ["# #1721：假設 H134 日本大型新基金設定日 → 東京定盤前 USDJPY", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；USDJPY Dukascopy 每小時（東京 9:00→10:00）；分鐘口徑（9:00→9:55，2022-09 起）只報；單位：點子；只讀研究",
           f"- 事件表只包而家仲存在嘅基金（倖存者偏差）；其他日子 9 點鐘平均 {bp(h[h.index >= '2016-01-01'].mean())}", "", "| 首日淨資產門檻 | 事件日數 | 設定日（t） | 翌營業日（t） | 兩日合計（t） | 分鐘口徑 設定日／翌日（次數） |", "|---|---|---|---|---|---|"]; keep = {}
    for th, lab in ((10000, "≥ 100 億（只報）"), (30000, "**≥ 300 億（主）**"), (100000, "≥ 1000 億（只報）")):
        g = E[E.first_aum_mn_jpy >= th].groupby("first_date").first_aum_mn_jpy.sum(); d0 = g.index; d1 = pd.DatetimeIndex([nxt(d) for d in d0])
        r0 = pd.Series(h.reindex(d0).values, index=d0); r1 = pd.Series(h.reindex(d1).values, index=d0); m0, mm1 = m1.reindex(d0).dropna(), pd.Series(m1.reindex(d1).values, index=d0).dropna(); keep[th] = (g, r0, r1, d1)
        out.append(f"| {lab} | {len(g)} | {bp(r0.mean())}（{ts(r0):+.2f}） | {bp(r1.mean())}（{ts(r1):+.2f}） | {bp((r0 + r1).mean())}（{ts(r0 + r1):+.2f}） | {bp(m0.mean())}／{bp(mm1.mean())}（{len(m0)}） |")
    g, r0, r1, d1 = keep[30000]; res = []
    for lab, r, days in (("設定日", r0, r0.index), ("翌營業日", r1, d1)):
        J = pd.DataFrame({"r": r.values, "a": np.log(g.values), "b2": [d in b2 for d in days]}, index=r.index).dropna(); b, tb, _ = HR.ols(J.a, J.r * 1e4); x = J.r[~J.b2]; net = J.r - COST
        l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]; ok = J.r.mean() > 0 and ts(J.r) >= 3.3 and b > 0 and tb >= 1.5 and x.mean() > 0 and ts(x) >= 2.5 and l3.sum() > 0 and l12.sum() > 0; res.append(ok)
        out += ["", f"- **{lab}**（主門檻）：{bp(J.r.mean())}（t {ts(J.r):+.2f}，{len(J)} 次，為正 {100 * (J.r > 0).mean():.0f}%）；對 log 首日淨資產斜率 {b:+.2f}（t {tb:+.2f}）；剔走第 2 營業日 {bp(x.mean())}（t {ts(x):+.2f}，{len(x)}）；扣成本最近 3 年合計 {bp(l3.sum())}（{len(l3)} 次）、最近 12 個月 {bp(l12.sum())}（{len(l12)} 次）",
                "  - 按年：" + "、".join(f"{y} {bp(v.mean())}（{len(v)}）" for y, v in J.r.groupby(J.index.year))]
    eq = E[(E.first_aum_mn_jpy >= 30000) & (E.asset_kind == 1)].groupby("first_date").first_aum_mn_jpy.sum(); q0 = h.reindex(eq.index).dropna(); q1 = pd.Series(h.reindex(pd.DatetimeIndex([nxt(d) for d in eq.index])).values, index=eq.index).dropna()
    out += ["", f"- 只計股票基金（事後敏感度，唔用嚟判）：設定日 {bp(q0.mean())}（t {ts(q0):+.2f}，{len(q0)}）；翌營業日 {bp(q1.mean())}（t {ts(q1):+.2f}）", f"- 判決：**{'✅ 合格' if any(res) else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
