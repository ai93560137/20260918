"""[IDEAS #11005] 假設 R6：高息港股除淨前 10 日跑贏恒指——富途除淨記錄＋#1651／#1652 冇用過嘅恒指成分股。
規格同門檻以 IDEAS 預先登記為準（11-16 UTC），只測一次。
用法：DIV_DIR=<快取> python3 research/strategy_search/hdiv3_11005.py → HDIV3_11005.md
富途除淨 CSV 由 GCS futu/research/dividends/ 讀（只讀），唔入 repo。"""
import datetime as dt
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H  # noqa: E402  Yahoo 日線

OUT = os.path.join(HERE, "HDIV3_11005.md")
CACHE = os.environ.get("DIV_DIR", "/tmp/futu_div")
COST = 0.0050
ts = H.ts


def futu_rehab():
    os.makedirs(CACHE, exist_ok=True); fn = os.path.join(CACHE, "rehab.csv")
    if not os.path.exists(fn) or os.path.getsize(fn) < 1000:
        open(fn, "wb").write(subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "scripts", "gcp_agent.py"), "cat", "--object",
                                             "futu/research/dividends/rehab_hsi_constituents.csv", "--bytes", "99999999"], capture_output=True).stdout)
    return pd.read_csv(fn, parse_dates=["ex_div_date"])


def seen_codes():
    s = open(os.path.join(HERE, "..", "..", "IDEAS.md"), encoding="utf-8").read(); out = set()
    for n in ("1651", "1652"):
        row = [x for x in s.split("\n") if x.startswith(f"| {n} |")][0]
        out |= set(re.findall(r"\b\d{4}\b", row.split("|")[3]))
    return out


def main():
    pc = lambda x: f"{100 * x:+.2f}%"  # noqa: E731
    R = futu_rehab(); R["c4"] = R.code.str[-4:]; seen = seen_codes()
    R = R[~R.c4.isin(seen)]; R["cash"] = R.per_cash_div.fillna(0) + R.special_dividend.fillna(0); R = R[R.cash > 0]
    hc, _ = H.fetch("^HSI"); hsi = hc.pct_change()
    rows, nstock = [], set()
    for c4, g in R.groupby("c4"):
        try:
            c, _ = H.fetch(c4 + ".HK")
        except Exception as exc:  # noqa: BLE001
            print("冇數據", c4, str(exc)[:60]); continue
        x = (c.pct_change() - hsi.reindex(c.index)).dropna(); raw = c.pct_change().dropna(); idx = x.index
        for _, e in g.iterrows():
            d = e.ex_div_date; k = idx.searchsorted(d)
            if k >= len(idx) or idx[k] != d or k < 11 or k + 10 >= len(idx) or d < pd.Timestamp("2015-01-01") or d > pd.Timestamp("2026-10-15"):
                continue
            prev = c.iloc[c.index.searchsorted(d) - 1]
            if e.cash / prev < 0.01 or x.iloc[k - 10:k].abs().max() > 0.3:
                continue
            nstock.add(c4)
            rows.append({"d": d, "code": c4, "pre": float(x.iloc[k - 10:k].sum()), "post": float(x.iloc[k + 1:k + 11].sum()),
                         "raw": float(raw.reindex(idx).iloc[k - 10:k].sum()), "y": e.cash / prev})
    E = pd.DataFrame(rows)
    P = E.groupby("d").pre.mean().sort_index(); Q = E.groupby("d").post.mean().sort_index(); W = E.groupby("d").raw.mean().sort_index()
    a, b = P[P.index < "2021-01-01"], P[P.index >= "2021-01-01"]; n = P - COST
    l3, l12 = n[n.index >= "2023-11-01"], n[n.index >= "2025-11-01"]
    enough = len(P) >= 60
    sup = P.mean() > 0 and ts(P) >= 3; keep = a.mean() > 0 and b.mean() >= 0.75 * a.mean()
    mon = n.mean() > 0 and ts(n) >= 2 and l3.sum() > 0 and l12.sum() > 0
    out = ["# #11005：假設 R6 除淨前追息——富途除淨記錄＋未用過嘅恒指成分股", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；未用過嘅成分股 {R.c4.nunique()} 隻有派息記錄，符合息率 ≥ 1% 嘅 {len(nstock)} 隻、{len(E)} 次派息、{len(P)} 個除淨日（按日聚類）；股價 Yahoo；超額＝個股 − 恒指；只讀研究，只測一次",
           f"- 用到嘅股票：{' '.join(sorted(nstock))}", "",
           "| 期間 | 除淨日數 | 前窗超額（t） | 為正 | 後窗超額（t） | 前窗原始（唔對沖） |", "|---|---|---|---|---|---|"]
    for lab, lo, hi in (("2015–2026", "2015-01-01", "2026-12-31"), ("2015–2020", "2015-01-01", "2020-12-31"), ("2021–2026", "2021-01-01", "2026-12-31"), ("最近 3 年", "2023-11-01", "2026-12-31")):
        x = P[(P.index >= lo) & (P.index <= hi)]; y = Q[(Q.index >= lo) & (Q.index <= hi)]; z = W[(W.index >= lo) & (W.index <= hi)]
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())}（{ts(x):+.2f}） | {100 * (x > 0).mean():.0f}% | {pc(y.mean())}（{ts(y):+.2f}） | {pc(z.mean())}（{ts(z):+.2f}） |")
    out += ["", f"- 支持（t ≥ 3）：{'✓' if sup else '✗'}；冇減弱（2021 後 ≥ 之前 75%）：{'✓' if keep else '✗'}；賺錢（扣 0.50%）：{'✓' if mon else '✗'}——淨 {pc(n.mean())}（t {ts(n):+.2f}），最近 3 年合計 {pc(l3.sum())}（{len(l3)}），最近 12 個月 {pc(l12.sum())}（{len(l12)}）",
            "- 逐年前窗超額：" + "、".join(f"{y_} {100 * x.mean():+.2f}%〔{len(x)}〕" for y_, x in P.groupby(P.index.year)), ""]
    if not enough:
        verdict = "⏸ 事件少過 60 個，只報唔判"
    else:
        verdict = "✅ 合格" if (sup and keep and mon) else ("🟡 統計支持但減弱／賺錢未過" if sup else "❌ 唔合格")
    out += [f"## 判決：**{verdict}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
