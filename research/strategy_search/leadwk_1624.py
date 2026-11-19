"""[IDEAS #1624] 假設 H39：跨資產「今個星期 → 下個星期」領先落後，機械式前半搵（–2012）、後半驗（2013–2026）。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/leadwk_1624.py → LEADWK_1624.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import batch6_1462 as B6   # noqa: E402
import bondext_1598 as B0  # noqa: E402
import yfix                # noqa: E402

OUT = os.path.join(HERE, "LEADWK_1624.md")


def px(tk):
    f = B6.ohlc(tk); f = yfix.fix(f) if tk.endswith("=F") else f; c = f.c[f.c > 0]; c = c[(c.index >= "1990-01-01") & (c.index <= "2026-10-31") & (c.index.dayofweek < 5)]; return c


def wk_last(c):
    return c.groupby(c.index.to_period("W-FRI")).last()


def wk_first(c):
    return c.groupby(c.index.to_period("W-FRI")).first()


SIG = {"標普": lambda: np.log(wk_last(px("^GSPC"))).diff(), "美債孳息變動": lambda: wk_last(B0.fred("DGS10")).diff(), "黃金": lambda: np.log(wk_last(px("GC=F"))).diff(), "原油": lambda: np.log(wk_last(B0.fred("DCOILWTICO").pipe(lambda s: s[s > 0]))).diff(),
       "VIX 變動": lambda: wk_last(B0.fred("VIXCLS")).diff(), "美元指數": lambda: np.log(wk_last(B0.fred("DTWEXBGS"))).diff()}
TGT = {"標普": ("^GSPC", 0.0003, False), "納指": ("^NDX", 0.0003, False), "DAX": ("^GDAXI", 0.0003, True), "富時": ("^FTSE", 0.0003, True), "日經": ("^N225", 0.0003, True), "ASX200": ("^AXJO", 0.0003, True),
       "黃金": ("GC=F", 0.0004, False), "白銀": ("SI=F", 0.0008, False), "原油": ("CL=F", 0.0008, False)}


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 60 and x.std() > 0 else 0.0


def main():
    S = {k: f().dropna() for k, f in SIG.items()}; T = {}
    for k, (tk, cost, skip) in TGT.items():
        c = px(tk); r = (np.log(wk_last(c)) - np.log(wk_first(c))) if skip else np.log(wk_last(c)).diff(); T[k] = (r.dropna(), cost)
    out = ["# #1624：假設 H39 跨資產「今個星期 → 下個星期」領先落後——機械式前半搵、後半驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；週回報；非美國指數嘅下一週由第一個交易日收市起計；發現期 –2012-12（|t| ≥ 3.5），驗證期 2013-01–2026-10；單位 %", "",
           "| 訊號 → 目標 | 方向 | 發現期每週（t，週數） | 驗證期每週（t） | 驗證期扣成本（t） | 最近 5 年扣成本 | 通過 | 賺錢 |", "|---|---|---|---|---|---|---|---|"]
    ncell = nsel = npass = nmoney = 0; best = (0, "")
    for sn, s in S.items():
        for tn, (t, cost) in T.items():
            x = (np.sign(s).shift(1) * t).dropna(); x = x[x != 0]; x.index = x.index.to_timestamp(how="end"); d, v = x[x.index < "2013-01-01"], x[x.index >= "2013-01-01"]; ncell += 1; td = ts(d)
            if abs(td) > abs(best[0]):
                best = (td, f"{sn} → {tn}")
            if abs(td) < 3.5:
                continue
            sg = np.sign(d.mean()); d, v = sg * d, sg * v; n = v - cost; n5 = n[n.index >= "2021-11-01"]; ps = v.mean() > 0 and ts(v) >= 2.5 and v.mean() >= d.mean() / 2; mn = ps and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0; nsel += 1; npass += ps; nmoney += mn
            out.append(f"| {sn} → {tn} | {'順向' if sg > 0 else '反向'} | {100 * d.mean():+.3f}（{ts(d):+.1f}，{len(d)}） | {100 * v.mean():+.3f}（{ts(v):+.1f}） | {100 * n.mean():+.3f}（{ts(n):+.1f}） | {100 * n5.mean():+.3f} | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} |")
    out += ["", f"- 共 {ncell} 格；入選 {nsel} 格；通過驗證 {npass} 格；賺錢 {nmoney} 格；發現期 |t| 最大嗰格：{best[1]}（t {best[0]:+.2f}）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
