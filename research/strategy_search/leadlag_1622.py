"""[IDEAS #1622] 假設 H37：跨資產「今日 → 聽日」領先落後，機械式前半搵（–2012）、後半驗（2013–2026），期貨日期已修正。
規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。用法：python3 research/strategy_search/leadlag_1622.py → LEADLAG_1622.md"""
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

OUT = os.path.join(HERE, "LEADLAG_1622.md")


def ycc(tk):
    f = B6.ohlc(tk); f = yfix.fix(f) if tk.endswith("=F") else f; c = f.c[f.c > 0]; return c.pct_change().dropna()


def yoc(tk):
    f = B6.ohlc(tk); f = f[(f.o > 0) & (f.c > 0) & (f.o != f.c)]; return (f.c / f.o - 1)


def clip(r):
    r = r[(r.index >= "1990-01-01") & (r.index <= "2026-10-31") & (r.index.dayofweek < 5)]; return r[r.abs() < 0.25]


SIG = {"標普": lambda: ycc("^GSPC"), "美債孳息變動": lambda: B0.fred("DGS10").diff().dropna() / 100, "黃金": lambda: ycc("GC=F"), "原油": lambda: B0.fred("DCOILWTICO").pipe(lambda s: s[s > 0]).pct_change().dropna(),
       "VIX 變動": lambda: B0.fred("VIXCLS").diff().dropna() / 100, "美元指數": lambda: B0.fred("DTWEXBGS").pct_change().dropna()}
TGT = {"標普": (lambda: ycc("^GSPC"), 0.0002), "納指": (lambda: ycc("^NDX"), 0.0002), "黃金": (lambda: ycc("GC=F"), 0.0003), "白銀": (lambda: ycc("SI=F"), 0.0006), "原油": (lambda: ycc("CL=F"), 0.0006),
       "DAX（開→收）": (lambda: yoc("^GDAXI"), 0.0002), "富時（開→收）": (lambda: yoc("^FTSE"), 0.0002), "日經（開→收）": (lambda: yoc("^N225"), 0.0002), "ASX200（開→收）": (lambda: yoc("^AXJO"), 0.0002)}


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 100 and x.std() > 0 else 0.0


def main():
    S = {k: clip(f()) for k, f in SIG.items()}; T = {k: (clip(f()), c) for k, (f, c) in TGT.items()}
    out = ["# #1622：假設 H37 跨資產「今日 → 聽日」領先落後——機械式前半搵、後半驗", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；訊號＝美國 t 日收市嘅升跌；目標＝之後第一個交易日（嚴格遲過訊號日）；期貨日期已修正；發現期 –2012-12（|t| ≥ 3.5），驗證期 2013-01–2026-10；單位 %", "",
           "| 訊號 → 目標 | 方向 | 發現期每日（t，日數） | 驗證期每日（t） | 驗證期扣成本（t） | 最近 5 年扣成本 | 通過 | 賺錢 |", "|---|---|---|---|---|---|---|---|"]
    ncell = nsel = npass = nmoney = 0
    for sn, s in S.items():
        for tn, (t, cost) in T.items():
            idx = t.index; k = s.index.searchsorted(idx, side="left") - 1; ok = k >= 0; sig = pd.Series(np.sign(s.values[k[ok]]), index=idx[ok]); x = (sig * t[idx[ok]]).dropna(); x = x[sig != 0]
            d, v = x[x.index < "2013-01-01"], x[x.index >= "2013-01-01"]; ncell += 1; td = ts(d)
            if abs(td) < 3.5:
                continue
            sg = np.sign(d.mean()); d, v = sg * d, sg * v; n = v - cost; n5 = n[n.index >= "2021-11-01"]; ps = v.mean() > 0 and ts(v) >= 2.5 and v.mean() >= d.mean() / 2; mn = ps and n.mean() > 0 and ts(n) >= 2 and n5.mean() > 0; nsel += 1; npass += ps; nmoney += mn
            out.append(f"| {sn} → {tn} | {'順向' if sg > 0 else '反向'} | {100 * d.mean():+.3f}（{ts(d):+.1f}，{len(d)}） | {100 * v.mean():+.3f}（{ts(v):+.1f}） | {100 * n.mean():+.3f}（{ts(n):+.1f}） | {100 * n5.mean():+.3f} | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} |")
    out += ["", f"- 共 {ncell} 格；入選 {nsel} 格；通過驗證 {npass} 格；賺錢 {nmoney} 格", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
