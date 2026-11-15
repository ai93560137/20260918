"""[IDEAS #1690] 假設 H103：一個鐘大上落之後，下一個鐘順勢定反轉。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/jump_1690.py → JUMP_1690.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "JUMP_1690.md")
A = dict(SC.A); A["BTCUSD"] = (0.0006, "2021-01-01"); A["XAGUSD"] = (0.0004, "2016-01-01")


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 60 and x.std() > 0 else 0.0


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    rows = []
    for sym, (cost, split) in A.items():
        try:
            s = SC.load(sym)
        except Exception:  # noqa: BLE001
            continue
        s = s[s.index <= "2026-10-31 23:00"]; lon = s.index.tz_convert("Europe/London"); h = pd.Series(lon.hour, index=s.index); sd = s.rolling(500).std().shift(1); gap = pd.Series(s.index, index=s.index).diff().dt.total_seconds() / 3600
        ok1 = (gap.shift(-1) == 1) & (h < 19) if sym != "BTCUSD" else (gap.shift(-1) == 1)
        ok3 = ok1 & (gap.shift(-2) == 1) & (gap.shift(-3) == 1) & ((h < 17) if sym != "BTCUSD" else True)
        sig = (s.abs() >= 3 * sd) & (s.abs() < 0.08); f1 = s.shift(-1); f3 = s.shift(-1) + s.shift(-2) + s.shift(-3); sp = pd.Timestamp(split, tz="UTC")
        for lab, f, ok in (("下一個鐘", f1, ok1), ("之後三個鐘", f3, ok3)):
            m = sig & ok; x = (np.sign(s) * f)[m].dropna(); a, b, b3 = x[x.index < sp], x[x.index >= sp], x[x.index >= "2023-11-01"]; ta = ts(a); sg = np.sign(a.mean()) if len(a) else 1; n = sg * b - cost
            val = abs(ta) >= 3.5 and ts(sg * b) >= 2.5 and sg * b.mean() >= 0.75 * abs(a.mean()) and sg * b3.mean() > 0; mon = val and n.mean() > 0 and ts(n) >= 2
            rows.append((sym, lab, len(a), a.mean() if len(a) else np.nan, ta, len(b), b.mean(), ts(b), b3.mean(), n.mean(), ts(n), val, mon))
    out = ["# #1690：假設 H103 一個鐘大上落（≥ 3 個標準差）之後，順勢定反轉", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；統計量＝sign(大上落)×之後回報（正＝順勢，負＝反轉）；單位：點子；只讀研究", "",
           "| 品種 | 持有 | 前半次數 | 前半每次（t） | 後半次數 | 後半每次（t） | 最近 3 年 | 後半扣成本（按前半方向，t） | 驗證 | 賺錢 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r[0]} | {r[1]} | {r[2]} | {bp(r[3])}（{r[4]:+.2f}） | {r[5]} | {bp(r[6])}（{r[7]:+.2f}） | {bp(r[8])} | {bp(r[9])}（{r[10]:+.2f}） | {'✅' if r[11] else '❌'} | {'✅' if r[12] else '❌'} |")
    out += ["", f"- 前半 |t| ≥ 3.5 嘅格數 {sum(abs(r[4]) >= 3.5 for r in rows)}；驗證通過 {sum(r[11] for r in rows)}；賺錢 {sum(r[12] for r in rows)}", f"- 判決：**{'✅ 有發現（要再查）' if any(r[12] for r in rows) else '❌ 冇發現'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
