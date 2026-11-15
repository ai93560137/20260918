"""[IDEAS #1616] 假設 H32：「每月第幾個交易日」規律，機械式前半搵（–2012）、後半驗（2013–2026）。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/domscan_1616.py → DOMSCAN_1616.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bondext_1598 as B0  # noqa: E402
import premia_1453 as PM   # noqa: E402
import yfix                # noqa: E402

OUT = os.path.join(HERE, "DOMSCAN_1616.md")
A = {"黃金": ("y", "GC=F", 0.0003), "白銀": ("y", "SI=F", 0.0006), "原油": ("f", "DCOILWTICO", 0.0006), "標普": ("y", "^GSPC", 0.0002), "納指": ("y", "^NDX", 0.0002), "DAX": ("y", "^GDAXI", 0.0002), "富時": ("y", "^FTSE", 0.0002),
     "日經": ("y", "^N225", 0.0002), "EURUSD": ("f", "DEXUSEU", 0.0001), "USDJPY": ("f", "DEXJPUS", 0.0001), "美債 10 年孳息（對照，單位＝孳息變動）": ("d", "DGS10", 0.0)}


def rets(kind, tk):
    if kind == "y":
        s = PM.series(tk); s = yfix.fix(s) if tk.endswith("=F") else s; r = s.pct_change()
    elif kind == "f":
        s = B0.fred(tk); s = s[s > 0]; r = s.pct_change()
    else:
        r = B0.fred(tk).diff() / 100
    r = r.dropna(); return r[(r.index >= "1990-01-01") & (r.index <= "2026-10-31") & (r.abs() < 0.25)]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 30 and x.std() > 0 else 0.0


def main():
    out = ["# #1616：假設 H32「每月第幾個交易日」規律——機械式前半搵、後半驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；日線；位置＝月頭第 1–10 日、月尾倒數第 1–10 日；發現期 –2012-12（|t| ≥ 3.5 入選），驗證期 2013-01–2026-10；回報單位 %（對照行係孳息變動，基點）；方向＝發現期方向", "",
           "| 資產 | 位置 | 方向 | 發現期每次（t，次數） | 驗證期每次（t，次數） | 驗證期扣成本（t） | 最近 5 年扣成本 | 通過 | 賺錢 |", "|---|---|---|---|---|---|---|---|---|"]
    ncell = npass = nmoney = nsel = 0
    for nm, (kind, tk, cost) in A.items():
        r = rets(kind, tk); m = pd.Series(r.index.to_period("M"), index=r.index); fwd = m.groupby(m).cumcount(); back = m.groupby(m).cumcount(ascending=False); ctrl = kind == "d"
        for lab, sel in [(f"月頭第 {k + 1} 日", fwd == k) for k in range(10)] + [(f"倒數第 {k + 1} 日", back == k) for k in range(10)]:
            x = r[sel]; d, v = x[x.index < "2013-01-01"], x[x.index >= "2013-01-01"]; ncell += 0 if ctrl else 1; t = ts(d)
            if abs(t) < 3.5:
                continue
            sg = np.sign(d.mean()); d, v = sg * d, sg * v; n = v - cost; n5 = n[n.index >= "2021-11-01"]; ps = v.mean() > 0 and ts(v) >= 2.5 and v.mean() >= d.mean() / 2; mn = ps and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0
            if not ctrl:
                nsel += 1; npass += ps; nmoney += mn
            out.append(f"| {nm} | {lab} | {'做多' if sg > 0 else '做空'} | {100 * d.mean():+.3f}（{ts(d):+.1f}，{len(d)}） | {100 * v.mean():+.3f}（{ts(v):+.1f}，{len(v)}） | {100 * n.mean():+.3f}（{ts(n):+.1f}） | {100 * n5.mean():+.3f} | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} |")
    out += ["", f"- 共 {ncell} 格（唔計對照）；入選 {nsel} 格；通過驗證 {npass} 格；賺錢 {nmoney} 格", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
