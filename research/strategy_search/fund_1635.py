"""[IDEAS #1635] 歐元中午前做空（EURUSD 倫敦 11–13 點）嘅基金關。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/fund_1635.py → FUND_1635.md（要先跑過 fund_1464.py）"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "student_offline"))
import batch6_1462 as B6      # noqa: E402
import bondext_px_1599 as BX  # noqa: E402
import eurtarget_1633 as ET   # noqa: E402
import fixusd_1571 as FX      # noqa: E402
import fund_1464 as F         # noqa: E402
import fund_1467 as G         # noqa: E402
import fund_1470 as F3        # noqa: E402
import fund_1481 as F9        # noqa: E402

OUT = os.path.join(HERE, "FUND_1635.md")


def monthly(d, idx):
    return d.groupby(d.index.to_period("M")).sum().reindex(idx).fillna(0.0)


def main():
    m0, idx, target = G.base(); w = -FX.window("EURUSD_ALL", (11, 12)); split = pd.Period(f"{F.SPLIT}-01", "M"); T = ET.target_days(2003, 2026)
    L = ["# #1635：歐元中午前做空（EURUSD 倫敦 11–13 點）嘅基金關", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；{idx[0]}–{idx[-1]}；只讀研究", ""]
    st = monthly(w - 0.00008, idx); t = float(st.mean() / st.std(ddof=1) * np.sqrt(len(st)))
    ok = F3.judge(L, "#1635 主檢驗：全部日子、成本 0.008%／日", st, m0, target, True, f"每月淨 {100 * st.mean():+.3f}%（t {t:+.2f}）", split)
    for lab, d in (("成本 0.012%／日", w - 0.00012), ("成本 0.008%、剔除 TARGET 假期（事後規則，描述）", (w - 0.00008)[~w.index.isin(T)])):
        F3.judge(L, f"描述：{lab}", monthly(d, idx), m0, target, True, "", split)
    zn = B6.ohlc("ZN=F").c; zn = zn[zn > 0]; eq = F9.leg("^GSPC", zn, False, idx)[1].reindex(idx).fillna(0.0); bond = (BX.parts("IEF")[2] - 0.0004).reindex(idx).fillna(0.0)
    L += [f"- 每月相關：對股指月尾再平衡（美國）{np.corrcoef(st, eq)[0, 1]:+.2f}；對月尾債券腳（IEF）{np.corrcoef(st, bond)[0, 1]:+.2f}", "", "- 按年淨回報合計（%，成本 0.008%）：" + "；".join(f"{y} {100 * v:+.1f}" for y, v in st.groupby(st.index.year).sum().items()), "",
          f"## 總結：{'✅ 過基金關（主現象文獻已有；只出影子提案）' if ok else '❌ 唔過'}", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
