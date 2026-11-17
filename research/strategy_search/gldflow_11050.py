"""[IDEAS #11050] 假設 R51：GLD 一週持金量增加之後，下一週金價偏強。規格同門檻以 IDEAS 預先登記為準（11-17 12:30 UTC），只測一次。
數據：SPDR 官方 GLD 歷史檔（api.spdrgoldshares.com；條款禁止轉載 → 只放本機快取 GLD_XLSX，唔入 repo）＋Stooq 金銀日線。
用法：GLD_XLSX=<本機 xlsx> python3 -I research/strategy_search/gldflow_11050.py → GLDFLOW_11050.md"""
import datetime as dt
import os
import sys

import numpy as np
import openpyxl
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crowd_1558 as CW   # noqa: E402  price()
import hkctrl_1661 as HC  # noqa: E402

OUT = os.path.join(HERE, "GLDFLOW_11050.md")
XLSX = os.environ.get("GLD_XLSX", "/tmp/gld_archive.xlsx")
START, END, TC, SPLIT = "2005-06-01", "2026-10-31", 0.0005, "2016-01-01"


def holdings():
    ws = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)["US GLD Historical Archive"]; rows = list(ws.iter_rows(values_only=True)); h = rows[0]; i_d, i_t = h.index("Date"), h.index("Tonnes of Gold")
    out = {}
    for r in rows[1:]:
        try:
            out[pd.Timestamp(dt.datetime.strptime(str(r[i_d]).strip(), "%d-%b-%Y"))] = float(r[i_t])
        except (TypeError, ValueError):
            continue
    s = pd.Series(out).sort_index(); return s[s > 0]


def weekly(px):
    t = holdings(); px = px[px.index <= END].dropna(); fr = px.index[px.index.dayofweek == 4]; rows = []
    for f in fr:
        if f < pd.Timestamp(START):
            continue
        k = t.index.searchsorted(f) - 1   # 星期五之前最後一個持金日（唔用當日）
        if k < 6:
            continue
        F = t.iloc[k] / t.iloc[k - 5] - 1
        nxt = f + pd.Timedelta(days=7); p0, p1 = px.asof(f), px.asof(nxt)
        if nxt > pd.Timestamp(END) or not np.isfinite(p0) or not np.isfinite(p1):
            continue
        rows.append((f, F, p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "F", "r"]).set_index("d")


def slope(W):
    z = (W.F - W.F.mean()) / W.F.std(); b, t = HC.nw(np.column_stack([np.ones(len(W)), z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    G = weekly(CW.price("stooq:xauusd")); S = weekly(CW.price("stooq:xagusd"))
    b, t = slope(G); A, B = G[G.index < SPLIT], G[G.index >= SPLIT]; ba, ta = slope(A); bb, tb = slope(B); bs, tS = slope(S)
    pos = (G.F > 0).astype(float); X = pos * G.r - TC * pos.diff().abs().fillna(pos.iloc[0])
    al, tal = HC.nw(np.column_stack([np.ones(len(X)), G.r.values]), X.values, lag=4); l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = l3.sum() > 0 and l12.sum() > 0; c5 = bs > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11050：假設 R51 GLD 持金量變動 → 下一週金價", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；SPDR GLD 每日持金噸數（本機快取，唔入 repo）＋Stooq 金銀；每週五取樣 {len(G)} 週（{G.index[0]:%Y-%m}–{G.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（F 每 1 個標準差嘅下週回報） | NW t |", "|---|---|---|",
           f"| **黃金全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2015） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2016 起） | {pc(bb)} | {tb:+.2f} |", f"| 白銀（跨資產） | {pc(bs)} | {tS:+.2f} |", "",
           f"- 交易版（F > 0 持有一週，扣 0.05%）：持倉週佔 {100 * pos.mean():.0f}%；alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 {pc(l3.sum())}（持有 {pc(G.r[G.index >= '2023-11-01'].sum())}）；最近 12 個月 {pc(l12.sum())}（持有 {pc(G.r[G.index >= '2025-11-01'].sum())}）",
           f"- 只報：同一週（F 計算期）金價回報同 F 相關 {float(np.corrcoef(G.F.values[1:], G.r.shift(1).dropna().values)[0, 1]):+.2f}（資金流係咪追價）",
           f"- (1) 斜率 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) 白銀：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
