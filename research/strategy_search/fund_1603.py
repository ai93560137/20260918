"""[IDEAS #1603] 月尾債券腳（IEF 每月最後 3 個交易日做多）嘅基金關。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/fund_1603.py → FUND_1603.md（要先跑過 fund_1464.py）"""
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
import fund_1464 as F         # noqa: E402
import fund_1467 as G         # noqa: E402
import fund_1470 as F3        # noqa: E402
import fund_1481 as F9        # noqa: E402

OUT = os.path.join(HERE, "FUND_1603.md")
COST = 0.0004


def main():
    m0, idx, target = G.base(); r, inw, w = BX.parts("IEF"); st = (w - COST).reindex(idx).fillna(0.0); zn = B6.ohlc("ZN=F").c; zn = zn[zn > 0]
    us = F9.leg("^GSPC", zn, False, idx)[1].reindex(idx).fillna(0.0); cu = float(np.corrcoef(st, us)[0, 1])
    L = ["# #1603：月尾債券腳（IEF 每月最後 3 個交易日做多）嘅基金關", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；{idx[0]}–{idx[-1]}；來回成本 {100 * COST:.2f}%；只讀研究", ""]
    t = float(st.mean() / st.std(ddof=1) * np.sqrt(len(st)))
    ok = F3.judge(L, "#1603 月尾債券腳", st, m0, target, True, f"#1599 已確認；呢段期間每月淨 {100 * st.mean():+.3f}%（t {t:+.2f}）", pd.Period(f"{F.SPLIT}-01", "M"))
    L += [f"- 同 #1466（美國股指月尾再平衡）每月相關 {cu:+.2f}（> 0.7 當同一條）→ {'同一條' if cu > 0.7 else '可以另計'}", "", "- 按年策略淨回報合計（%）：" + "；".join(f"{y} {100 * v:+.1f}" for y, v in st.groupby(st.index.year).sum().items()), "",
          f"## 總結：{'✅ 合格（只出影子提案）' if ok and cu <= 0.7 else '❌ 唔合格'}", ""]
    open(OUT, "w").write("\n".join(L) + "\n"); print("\n".join(L))


if __name__ == "__main__":
    main()
