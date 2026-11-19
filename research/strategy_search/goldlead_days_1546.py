"""[IDEAS #1546–#1547] 黃金帶頭：月內取樣日穩健性（月尾之前第 d 個交易日，d＝0…20），2006–2026 同 1986–2005。規則同 #1540 一字不改。
用法：python3 research/strategy_search/goldlead_days_1546.py → GOLDLEAD_DAYS_1546.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import goldlead_oos_1543 as GO  # noqa: E402
import persist_1523 as PS       # noqa: E402

OUT = os.path.join(HERE, "GOLDLEAD_DAYS_1546.md")


def run(D, start, end, d):
    idx = pd.bdate_range(min(s.index[0] for s in D.values()), max(s.index[-1] for s in D.values()))
    Pd = pd.DataFrame({n: s.reindex(idx, method="ffill", limit=5) for n, s in D.items()}).shift(d); Vd = pd.DataFrame({n: (s.pct_change().rolling(60).std() * np.sqrt(252)).reindex(idx, method="ffill", limit=5) for n, s in D.items()}).shift(d)
    P = Pd.resample("ME").last(); V = Vd.resample("ME").last(); P = P[P.index <= end]; V = V.reindex(P.index); R = P.pct_change(fill_method=None); R = R.where(R.abs() < 1.0)
    own = np.sign(P / P.shift(12) - 1); g = own["黃金"]; lead = pd.DataFrame({n: g * s for n, s in GO.REL.items() if n in P.columns})
    Lr, _ = GO.port(lead, GO.REL, V, R, start); Or, _ = GO.port(own, GO.REL, V, R, start); a, t, b = GO.ols(Lr, Or); sh = lambda x: float(x.mean() / x.std() * np.sqrt(12))  # noqa: E731
    return a, t, sh(Lr), sh(Or)


def block(title, D, start, end):
    rows = [run(D, start, end, d) for d in range(21)]; A = np.array(rows); npos = int((A[:, 0] > 0).sum()); med = float(np.median(A[:, 0])); half = A[0, 0] / 2
    v = "穩健" if npos >= 17 and med >= half else ("脆弱" if (npos <= 13 or med <= 0) else "部分穩健")
    L = [f"## {title}", "", "| d（月尾之前第幾個交易日） | alpha／月 | t | 黃金帶頭 Sharpe | 自己訊號 Sharpe |", "|---|---|---|---|---|"] + [f"| {d} | {100 * r[0]:+.3f}% | {r[1]:+.2f} | {r[2]:.2f} | {r[3]:.2f} |" for d, r in enumerate(rows)]
    L += ["", f"- alpha 為正 {npos}／21；alpha 中位數 {100 * med:+.3f}%（d＝0 嘅一半＝{100 * half:+.3f}%）；t 中位數 {np.median(A[:, 1]):+.2f}（範圍 {A[:, 1].min():+.2f} 至 {A[:, 1].max():+.2f}）；t ≥ 2 嘅版本 {int((A[:, 1] >= 2).sum())}／21",
          f"- 黃金帶頭 Sharpe 中位數 {np.median(A[:, 2]):.2f}（範圍 {A[:, 2].min():.2f} 至 {A[:, 2].max():.2f}）；自己訊號 Sharpe 中位數 {np.median(A[:, 3]):.2f}", f"- 判決：**{v}**", ""]
    return L, v


def main():
    out = ["# #1546–#1547：黃金帶頭——月內取樣日穩健性", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；規則同 #1540 一字不改，只係每月取樣日改做月尾之前第 d 個交易日（訊號同持倉期一齊移）；只讀研究", ""]
    L1, v1 = block("#1546：2006–2026", GO.daily_new(), PS.START, PS.END); L2, v2 = block("#1547：1986–2005", GO.daily_old(), "1986-01-31", "2005-12-31")
    tot = "✅ 兩段都穩健，過到取樣日檢查" if v1 == v2 == "穩健" else ("❌ 有一段脆弱，結果靠取樣時點" if "脆弱" in (v1, v2) else "部分穩健：方向一致，但強度受取樣日影響")
    out += L1 + L2 + [f"## 總判決", "", f"- 2006–2026：{v1}；1986–2005：{v2} → **{tot}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
