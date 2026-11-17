"""[IDEAS #11036] 假設 R37：A 股融資盤每日淨買入 → 之後 A 股回報（前半定方向、後半驗）。規格同門檻以 IDEAS 預先登記為準，只測一次。
數據：東方財富數據中心公開報表 RPTA_RZRQ_LSHJ（只用 GET、每頁停 1.2 秒、請求唔帶任何個人資料）→ research/macro_data/eastmoney_margin_daily.csv
用法：python3 research/strategy_search/margin_11036.py [fetch] → MARGIN_11036.md"""
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H     # noqa: E402  Yahoo 日線
import hkctrl_1661 as HC  # noqa: E402  nw

OUT = os.path.join(HERE, "MARGIN_11036.md")
CSV = os.path.join(HERE, "..", "macro_data", "eastmoney_margin_daily.csv")
BASE = "https://datacenter-web.eastmoney.com/api/data/v1/get"
END, TC, SPLIT = "2026-10-31", 0.0010, "2019-01-01"


def fetch():
    rows, n = {}, 1
    while True:
        q = {"reportName": "RPTA_RZRQ_LSHJ", "columns": "DIM_DATE,RZYE,RZJME,RZMRE,RQYE", "sortColumns": "DIM_DATE", "sortTypes": "-1", "pageSize": "500", "pageNumber": str(n), "source": "WEB", "client": "WEB"}
        r = json.load(urllib.request.urlopen(urllib.request.Request(BASE + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "Mozilla/5.0"}), timeout=60)).get("result") or {}
        data = r.get("data") or []
        for x in data:
            rows[str(x["DIM_DATE"])[:10]] = x
        print(n, len(data), r.get("pages"), flush=True); time.sleep(1.2)
        if not data or n >= int(r.get("pages") or 1):
            break
        n += 1
    with open(CSV, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["date", "rzye", "rzjme", "rzmre", "rqye"])
        for d in sorted(rows):
            x = rows[d]; w.writerow([d, x.get("RZYE"), x.get("RZJME"), x.get("RZMRE"), x.get("RQYE")])
    print(len(rows), "日 →", CSV)


def sh(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(252)) if len(x) > 60 and x.std() > 0 else float("nan")


def frame(tk):
    m = pd.read_csv(CSV, parse_dates=["date"]).set_index("date").sort_index()
    F = (m.rzjme.rolling(5).sum() / m.rzye.shift(5)).rename("F")
    c, _ = H.fetch(tk); c = c[c.index <= END]; r = c.pct_change().rename("r")
    d = pd.concat([r, F.reindex(r.index.union(F.index)).ffill(limit=3).reindex(r.index)], axis=1).dropna(subset=["r"]); return d


def alpha(x, r):
    b, t = HC.nw(np.column_stack([np.ones(len(x)), r.values]), x.values, lag=10); return b[0], t[0], b[1]


def strat(d, direction, lag=2):
    f = d.F.shift(lag); pos = ((np.sign(f) == direction) & f.notna()).astype(float)
    return pos * d.r - TC * pos.diff().abs().fillna(0), pos, f


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    d = frame("510300.SS"); d = d[d.index >= "2011-01-01"]   # 11-17：Yahoo 000300.SS 冇歷史，改用滬深 300 ETF（跑之前登記）; f2 = d.F.shift(2)
    A = d[d.index < SPLIT]; ok1 = f2.reindex(A.index).notna()
    z = (f2 / f2.std()); bA, tA = HC.nw(np.column_stack([np.ones(int(ok1.sum())), z.reindex(A.index)[ok1].values]), A.r[ok1].values, lag=10)
    direction = 1 if bA[1] > 0 else -1
    B = d[d.index >= SPLIT]; ok2 = f2.reindex(B.index).notna(); bB, tB = HC.nw(np.column_stack([np.ones(int(ok2.sum())), z.reindex(B.index)[ok2].values]), B.r[ok2].values, lag=10)
    X, pos, _ = strat(d, direction); XB = X[X.index >= SPLIT]; rB = d.r[d.index >= SPLIT]
    a, t, beta = alpha(XB, rB); l3, l12 = XB[XB.index >= "2023-11-01"], XB[XB.index >= "2025-11-01"]; a3, t3, _ = alpha(l3, rB.reindex(l3.index))
    e = frame("3188.HK"); e = e[e.index >= SPLIT]; XE, _, _ = strat(e, direction); aE, tE, _ = alpha(XE, e.r)
    X3, _, _ = strat(d, direction, 3); X3 = X3[X3.index >= SPLIT]; aL, tL, _ = alpha(X3, rB)
    c1 = a > 0 and t >= 2.5; c2 = sh(XB) >= 0.5 and sh(XB) > sh(rB); c3 = l3.sum() > 0 and l12.sum() > 0 and a3 > 0; c4 = aE > 0; c5 = aL > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11036：假設 R37 A 股融資盤每日淨買入 → 之後 A 股回報（前半定方向、後半驗）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；東方財富融資融券每日合計；F＝5 日融資淨買入 ÷ 5 日前融資餘額；d 日持倉只用到 d−2 日嘅 F；轉倉 0.10%；只讀研究，只測一次", "",
           f"- **前半（2012-05–2018）定方向**：翌日回報對 F（標準化）斜率 {1e4 * bA[1]:+.2f} 點子（t {tA[1]:+.2f}）→ 方向＝**{'順住融資盤（F > 0 先持有）' if direction > 0 else '反向（F < 0 先持有）'}**",
           f"- 後半（2019–2026）同一迴歸：斜率 {1e4 * bB[1]:+.2f} 點子（t {tB[1]:+.2f}）", "",
           "| 後半（判決用） | 日數 | 年化 | Sharpe | alpha 年化（t） | beta |", "|---|---|---|---|---|---|",
           f"| **策略（滬深 300 ETF 510300）** | {len(XB)} | {pc(XB.mean() * 252)} | {sh(XB):+.2f} | {pc(a * 252)}（{t:+.2f}） | {beta:+.2f} |",
           f"| 一直持有 | {len(rB)} | {pc(rB.mean() * 252)} | {sh(rB):+.2f} | — | 1 |",
           f"| 最近 3 年 | {len(l3)} | {pc(l3.mean() * 252)} | {sh(l3):+.2f} | {pc(a3 * 252)}（{t3:+.2f}） | |",
           f"| 最近 12 個月 | {len(l12)} | 合計 {pc(l12.sum())} | {sh(l12):+.2f} | | |",
           f"| 3188.HK 同一規則 | {len(XE)} | {pc(XE.mean() * 252)} | {sh(XE):+.2f} | {pc(aE * 252)}（{tE:+.2f}） | |",
           f"| 訊號再遲一日 | {len(X3)} | {pc(X3.mean() * 252)} | {sh(X3):+.2f} | {pc(aL * 252)}（{tL:+.2f}） | |", "",
           f"- 後半持倉日佔 {100 * pos[pos.index >= SPLIT].mean():.0f}%",
           f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) Sharpe ≥ 0.5 而且高過持有：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 3188.HK：{'✓' if c4 else '✗'}；(5) 遲一日：{'✓' if c5 else '✗'}",
           "- 後半按年：" + "、".join(f"{y} {pc(g.sum())}" for y, g in XB.groupby(XB.index.year)), "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    fetch() if sys.argv[1:] == ["fetch"] else main()
