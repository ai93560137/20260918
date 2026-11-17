"""[IDEAS #11052] 假設 R53：港股業績公佈前溢價（公佈前 5 個交易日跑贏恒指）。規格同門檻以 IDEAS 預先登記為準（11-17 12:34 UTC），只測一次。
用法：DIV_DIR=<富途派息快取> python3 research/strategy_search/hkearnprem_11052.py → HKEARNPREM_11052.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H        # noqa: E402
import hkpaydate_11007 as P  # noqa: E402

OUT = os.path.join(HERE, "HKEARNPREM_11052.md")
COST, SPLIT = 0.0035, "2021-07-01"


def win(c, hsi, k0, k1):
    if k0 < 0 or k1 >= len(c):
        return np.nan
    x = c.iloc[k1] / c.iloc[k0] - 1 - (hsi.asof(c.index[k1]) / hsi.asof(c.index[k0]) - 1); return x if abs(x) < 0.5 else np.nan


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    A = P.ann(); A = A[A.pub_date.astype(str).str.match(r"\d{4}/\d{2}/\d{2}")].copy(); A["pub"] = pd.to_datetime(A.pub_date)
    A = A[(A.pub >= "2016-01-01") & (A.pub <= "2026-09-30")].drop_duplicates(["code", "pub"]); hsi, _ = H.fetch("^HSI"); rows = []
    for code, g in A.groupby("code"):
        try:
            c, _ = H.fetch(code[-4:] + ".HK")
        except Exception as exc:  # noqa: BLE001
            print("冇數據", code, str(exc)[:50]); continue
        for d in g.pub:
            k = c.index.searchsorted(d)   # 公佈日（或之後第一個交易日）嘅位置
            if k >= len(c) or (c.index[k] - d).days > 4:
                continue
            pre = win(c, hsi, k - 6, k - 1); ctrl = win(c, hsi, k - 60, k - 55)
            rows.append((code, d, pre, ctrl))
    E = pd.DataFrame(rows, columns=["code", "d", "x", "ctrl"]).dropna(subset=["x"]).sort_values("d"); E["net"] = E.x - COST
    wk = E.d.dt.to_period("W")
    def ct(s):
        g = s.groupby(wk.loc[s.index]).mean(); return float(g.mean() / g.std(ddof=1) * np.sqrt(len(g))) if len(g) > 8 else float("nan")
    a, b = E[E.d < SPLIT], E[E.d >= SPLIT]; l3, l12 = E[E.d >= "2023-11-01"], E[E.d >= "2025-11-01"]
    c1 = E.net.mean() > 0 and ct(E.net) >= 2.5; c2 = a.net.mean() > 0 and b.net.mean() > 0 and b.net.mean() >= 0.8 * a.net.mean(); c3 = l3.net.sum() > 0 and l12.net.sum() > 0
    c4 = E.x.mean() > 0 and E.ctrl.mean() < E.x.mean(); ok = c1 and c2 and c3 and c4
    out = ["# #11052：假設 R53 港股業績公佈前溢價", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途派息公告日（＝業績日）{E.code.nunique()} 隻恒指成分股、{len(E)} 次；公佈前第 6 → 第 1 個交易日收市；超額＝股票 − 恒指；扣來回 0.35%；只讀研究，只測一次", "",
           "| 組 | 次數 | 平均 | 按週聚合 t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, s in (("未扣成本超額", E.x), ("**淨超額**", E.net), ("前半（–2021-06）淨", a.net), ("後半（2021-07 起）淨", b.net), ("最近 3 年淨", l3.net), ("最近 12 個月淨", l12.net), ("對照：公佈前 60→55 日（未扣成本）", E.ctrl.dropna())):
        out.append(f"| {lab} | {len(s)} | {pc(s.mean())} | {ct(s):+.2f} | {100 * (s > 0).mean():.0f}% | {pc(s.sum())} |")
    out += ["", f"- (1) 淨 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 近年：{'✓' if c3 else '✗'}；(4) 高過對照：{'✓' if c4 else '✗'}",
            "- 按年淨平均：" + "、".join(f"{y} {pc(g.mean())}（{len(g)}）" for y, g in E.net.groupby(E.d.dt.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
