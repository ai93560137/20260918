"""[IDEAS #1720] 假設 H133：日本 3 月／9 月「權利付最終日」收市前——指數基金買期貨做股息再投資。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/jpdivfut_1720.py → JPDIVFUT_1720.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import localfix_1587 as LF   # noqa: E402
import premia_1453 as PM     # noqa: E402

OUT = os.path.join(HERE, "JPDIVFUT_1720.md")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    pc = lambda x: f"{100 * x:+.3f}%"  # noqa: E731
    nk = PM.series("^N225"); r = nk.pct_change().dropna(); bd = nk.index; ev = []
    for y in range(2003, 2027):
        for m in (3, 9):
            mb = bd[(bd.year == y) & (bd.month == m)]
            if len(mb) < 10 or (y, m) > (2026, 9):
                continue
            k = 2 if mb[-1] >= pd.Timestamp("2019-07-16") else 3; ev.append(mb[-1 - k])
    ev = pd.DatetimeIndex(ev)
    h14 = LF.win("JPNIDXJPY", "Asia/Tokyo", (14,)); h1415 = LF.win("JPNIDXJPY", "Asia/Tokyo", (14, 15))
    last = pd.concat([h14[h14.index < "2024-11-05"], h1415[h1415.index >= "2024-11-05"]]).sort_index()
    x = last[last.index.isin(ev)]; oth = last[~last.index.isin(ev)]; cc = r[r.index.isin(ev)]; a, b = x[x.index < "2015-01-01"], x[x.index >= "2015-01-01"]; l6 = x.iloc[-6:]
    ok = x.mean() > 0 and ts(x) >= 3 and (len(a) == 0 or b.mean() >= a.mean()) and (l6 > 0).sum() >= 4 and l6.sum() > 0
    out = ["# #1720：假設 H133 日本 3 月／9 月權利付最終日收市前", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；日經每小時（Dukascopy，{last.index[0]:%Y-%m} 起）；最後一個鐘＝東京 14:00→15:00（2024-11-05 起收市延長，用 14:00→16:00）；只讀研究", "",
           f"- 事件日 {len(ev)} 個，有每小時數據 {len(x)} 個", f"- **最後一個鐘（主）**：平均 {pc(x.mean())}（t {ts(x):+.2f}），為正 {100 * (x > 0).mean():.0f}%；其他日子平均 {pc(oth.mean())}",
           f"- 2015 前 {pc(a.mean()) if len(a) else '—'}（{len(a)} 次）；2015 起 {pc(b.mean())}（{len(b)} 次，t {ts(b):+.2f}）", f"- 最近 6 次：" + "、".join(f"{d:%Y-%m} {pc(v)}" for d, v in l6.items()) + f"（合計 {pc(l6.sum())}）",
           f"- 全日收市→收市（只報，{len(cc)} 次）：平均 {pc(cc.mean())}（t {ts(cc):+.2f}）", f"- 判決：**{'✅ 合格（次數少，只算線索）' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
