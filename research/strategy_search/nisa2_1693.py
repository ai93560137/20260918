"""[IDEAS #1693] 假設 H106：新 NISA——每月第 2 個日本營業日東京 9–10 點美元兌日圓偏強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/nisa2_1693.py → NISA2_1693.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eurcheck_1590 as EC   # noqa: E402
import localfix_1587 as LF   # noqa: E402
import premia_1453 as PM     # noqa: E402

OUT = os.path.join(HERE, "NISA2_1693.md")
COST = 0.00008


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def welch(a, b):
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    nk = PM.series("^N225"); bd = nk.index[(nk.index >= "2016-01-01") & (nk.index <= "2026-10-31")]; rank = pd.Series(bd, index=bd).groupby(bd.to_period("M")).cumcount() + 1
    W = {h: LF.win("USDJPY", "Asia/Tokyo", (h,)) for h in (8, 9, 10)}; w = W[9].reindex(bd).dropna(); r = rank.reindex(w.index); new = w.index >= "2024-01-01"
    out = ["# #1693：假設 H106 新 NISA——每月第 2 個日本營業日東京 9–10 點美元兌日圓", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy USDJPY 每小時買入價；日本營業日＝日經 225 有成交嘅日子；單位：點子；只讀研究", "",
           "| 期間 | 第幾個營業日 | 次數 | 9–10 點（t） | 為正 | 8–9 點 | 10–11 點（t） |", "|---|---|---|---|---|---|---|"]
    for lab, m in (("2016–2023", ~new), ("2024-01 起", new)):
        for j in (1, 2, 3, 4, 5):
            x = w[m & (r == j)]; a8 = W[8].reindex(x.index); a10 = W[10].reindex(x.index)
            out.append(f"| {lab} | 第 {j} 個 | {len(x)} | {bp(x.mean())}（{ts(x):+.2f}） | {100 * (x > 0).mean():.0f}% | {bp(a8.mean())} | {bp(a10.mean())}（{ts(a10):+.2f}） |")
    a, old = w[new & (r == 2)], w[~new & (r == 2)]; y24, y25 = a[a.index < "2025"], a[a.index >= "2025"]; oth = w[new & (r != 2)]
    try:
        df = EC.yahoo("USDJPY=X"); t = df.index.tz_convert("Asia/Tokyo"); d = df[(t.hour == 9) & (t.minute == 0)]; yh = pd.Series(np.log(d.c / d.o).values, index=d.index.tz_convert("Asia/Tokyo").normalize().tz_localize(None)); yb = yh.reindex(a.index).dropna(); yo = yh.reindex(oth.index).dropna()
        ytxt = f"Yahoo 每小時（{yh.index[0]:%Y-%m} 起）：第 2 個營業日 {bp(yb.mean())}（t {ts(yb):+.2f}，{len(yb)} 次，{100 * (yb > 0).mean():.0f}% 為正）；其他日子 {bp(yo.mean())}；同 Dukascopy 同日相關 {np.corrcoef(yb, a.reindex(yb.index))[0, 1]:.2f}"; yok = yb.mean() > 0
    except Exception as exc:  # noqa: BLE001
        ytxt, yok = f"Yahoo 攞唔到：{str(exc)[:60]}", False
    sup = a.mean() > 0 and ts(a) >= 3 and welch(a, old) >= 2.5 and y24.mean() > 0 and y25.mean() > 0; mon = sup and (a - COST).mean() > 0 and ts(a - COST) >= 2.5
    out += ["", f"- 2024 起第 2 個營業日：{bp(a.mean())}（t {ts(a):+.2f}）；2024 年 {bp(y24.mean())}（{len(y24)} 次）、2025–2026 {bp(y25.mean())}（{len(y25)} 次）；對比 2016–2023 第 2 個營業日 Welch t {welch(a, old):+.2f}；對比 2024 起其他營業日（{bp(oth.mean())}）Welch t {welch(a, oth):+.2f}",
            f"- {ytxt}", f"- 扣成本 {bp((a - COST).mean())}（t {ts(a - COST):+.2f}）；最差一次 {bp(a.min())}；每年 12 次", f"- 支持 {'✓' if sup else '✗'}；第二來源 {'✓' if yok else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案；樣本細，要前向）' if (mon and yok) else ('❌ 證偽' if a.mean() <= 0 else '❌ 未過門檻')}**",
            "- 逐次（點子）：" + "、".join(f"{d_:%y-%m} {1e4 * v:+.0f}" for d_, v in a.items()), ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
