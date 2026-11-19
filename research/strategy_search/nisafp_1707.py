"""[IDEAS #1707] 假設 H120：新 NISA 第 2 營業日——分鐘口徑嘅「沽日圓＋買美元」指紋。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisafp_1707.py → NISAFP_1707.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixmin_1700 as FM   # noqa: E402
import premia_1453 as PM   # noqa: E402

OUT = os.path.join(HERE, "NISAFP_1707.md")
USD = {"EURUSD": -1, "GBPUSD": -1, "AUDUSD": -1, "USDCHF": 1, "USDCAD": 1}


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    nk = PM.series("^N225"); bd = nk.index[(nk.index >= "2022-09-01") & (nk.index <= "2026-10-31")]; rank = pd.Series(bd, index=bd).groupby(bd.to_period("M")).cumcount() + 1; b2 = bd[rank.values == 2]
    f = np.array([int((pd.Timestamp(d) + pd.Timedelta(hours=9)).tz_localize("Asia/Tokyo").timestamp()) for d in b2]); R = {}
    for s in ["USDJPY", "EURJPY", "GBPJPY"] + list(USD):
        t, c = FM.load(s); R[s] = pd.Series(FM.px_at(t, c, f + 3300) / FM.px_at(t, c, f) - 1, index=b2)
    R = pd.DataFrame(R).dropna(); new = R.index >= "2024-01-01"; jpy = R[["EURJPY", "GBPJPY"]].mean(axis=1); usd = pd.DataFrame({s: sg * R[s] for s, sg in USD.items()}).mean(axis=1); combo = 0.5 * R.USDJPY + 0.5 * usd
    out = ["# #1707：假設 H120 新 NISA 第 2 營業日——分鐘口徑嘅「沽日圓＋買美元」指紋", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；券商 M1；東京 9:00→9:55；每月第 2 個日本營業日；單位：點子；只讀研究", "",
           "| 序列 | 2022-09–2023（t，次數） | 2024 起（t，次數） | 2024 起為正 |", "|---|---|---|---|"]
    for lab, x in [("USDJPY（已知）", R.USDJPY), ("EURJPY", R.EURJPY), ("GBPJPY", R.GBPJPY), ("**日圓指紋（EURJPY＋GBPJPY）**", jpy)] + [(f"{s}（美元方向）", sg * R[s]) for s, sg in USD.items()] + [("**美元指紋（五個等權）**", usd), ("合併（USDJPY＋美元籃子各半）", combo)]:
        a, o = x[new], x[~new]; out.append(f"| {lab} | {bp(o.mean())}（{ts(o):+.2f}，{len(o)}） | {bp(a.mean())}（{ts(a):+.2f}，{len(a)}） | {100 * (a > 0).mean():.0f}% |")
    same = sum((sg * R[s][new]).mean() > 0 for s, sg in USD.items()); fj = jpy[new].mean() > 0 and ts(jpy[new]) >= 2.5; fu = usd[new].mean() > 0 and ts(usd[new]) >= 2.5 and same >= 4; ctl = abs(ts(jpy[~new])) < 2 and abs(ts(usd[~new])) < 2
    c = combo[new] - 0.00008; out += ["", f"- 日圓指紋 {'✓' if fj else '✗'}；美元指紋 {'✓' if fu else '✗'}（同號 {same}／5）；對照乾淨 {'✓' if ctl else '✗'}", f"- 合併交易扣成本每次 {bp(c.mean())}（t {ts(c):+.2f}），年化 Sharpe {c.mean() / c.std() * np.sqrt(12):.2f}；USDJPY 同美元籃子相關 {np.corrcoef(R.USDJPY[new], usd[new])[0, 1]:+.2f}",
                f"- 判決：**{'✅ 兩個指紋都支持（基金買美元、沽日圓）' if (fj and fu) else ('部分支持' if (fj or fu) else '❌ 唔支持')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
