"""[IDEAS #1725] 假設 H138：2,250 隻海外基金合計每日申購額做訊號——東京定盤前 USDJPY。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/aggflow_1725.py → AGGFLOW_1725.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "xau"))
import fixmin_1700 as FM     # noqa: E402
import hkreopen_1658 as HR   # noqa: E402
import trend_nisafix as NX   # noqa: E402

OUT = os.path.join(HERE, "AGGFLOW_1725.md"); COST = 0.00008


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    F = pd.read_csv(os.path.join(HERE, "..", "macro_data", "toushin_overseas_unhedged_daily_flow.csv"), parse_dates=["record_date"]).set_index("record_date").equity_mn_jpy / 100.0   # 億日圓
    jb = pd.DatetimeIndex(sorted(pd.Timestamp(d) for y in range(2022, 2027) for m in range(1, 13) for d in NX.business_days(y, m))); jb = jb[(jb >= "2022-09-01") & (jb <= "2026-10-31")]; b2 = {pd.Timestamp(NX.trade_day(y, m)) for y in range(2022, 2027) for m in range(1, 13)}
    t, c = FM.load("USDJPY"); base = np.array([int(pd.Timestamp(d).tz_localize("Asia/Tokyo").timestamp()) for d in jb]); A = pd.Series(FM.px_at(t, c, base + 595 * 60) / FM.px_at(t, c, base + 540 * 60) - 1, index=jb)
    Fj = F.reindex(jb); rel = Fj / Fj.rolling(250, min_periods=120).mean().shift(1)
    D = pd.DataFrame({"A": A, "S": rel.shift(1), "same": rel.shift(-1), "q": (rel.shift(1) >= rel.shift(1).rolling(250, min_periods=120).quantile(0.8).shift(1))}).dropna(); D = D[(D.index >= "2024-01-01") & ~D.index.isin(b2)]
    b, tb, _ = HR.ols(D.S, D.A * 1e4); bs, tbs, _ = HR.ols(D.same, D.A * 1e4); x = D.A[D.q]; net = x - COST; l12 = net[net.index >= "2025-11-01"]; ac = float(Fj.dropna().autocorr(1))
    ok = b > 0 and tb >= 2.5 and x.mean() > 0 and ts(x) >= 3 and net.sum() > 0 and l12.sum() > 0
    out = ["# #1725：假設 H138 全市場海外基金合計申購額 → 東京定盤前 USDJPY", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；USDJPY 券商 M1（東京 9:00→9:55）；2024-01–2026-10，已剔走每月第 2 個營業日；{len(D)} 日；單位：點子；只讀研究", "",
           f"- **已公佈申購額（T−2 成交）**：斜率 {b:+.2f} 點子／一倍平均（White t {tb:+.2f}）", f"- 策略（訊號喺過去 250 日最高兩成先做多）：{len(x)} 日，每次 {bp(x.mean())}（t {ts(x):+.2f}）；其他日子 {bp(D.A[~D.q].mean())}；扣成本 2024 起合計 {bp(net.sum())}、最近 12 個月 {bp(l12.sum())}（{len(l12)} 日）",
           f"- 同日劑量（T 日成交，事後先知，只作機制證據）：斜率 {bs:+.2f}（White t {tbs:+.2f}）", f"- 合計申購額一階自相關 {ac:+.2f}", f"- 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
