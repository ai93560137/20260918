"""[IDEAS #11046] 假設 R47：中國 M1−M2 增速剪刀差擴闊 → 之後一個月中資股偏強。規格同門檻以 IDEAS 預先登記為準（11-17 12:17 UTC），只測一次。
數據：東方財富數據中心 RPT_ECONOMY_CURRENCY_SUPPLY（公開，只用 GET）→ research/macro_data/eastmoney_cn_money_supply.csv
用法：python3 research/strategy_search/m1m2_11046.py → M1M2_11046.md"""
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H     # noqa: E402
import hkctrl_1661 as HC  # noqa: E402

OUT = os.path.join(HERE, "M1M2_11046.md")
CSV = os.path.join(HERE, "..", "macro_data", "eastmoney_cn_money_supply.csv")
BASE = "https://datacenter-web.eastmoney.com/api/data/v1/get"
START, END, TC, SPLIT = "2009-01-01", "2026-10-31", 0.0010, "2018-01-01"


def money():
    if not os.path.exists(CSV):
        q = {"reportName": "RPT_ECONOMY_CURRENCY_SUPPLY", "columns": "REPORT_DATE,BASIC_CURRENCY_SAME,CURRENCY_SAME", "pageSize": "500", "pageNumber": "1", "source": "WEB", "client": "WEB",
             "sortColumns": "REPORT_DATE", "sortTypes": "1"}
        r = json.load(urllib.request.urlopen(urllib.request.Request(BASE + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["result"]["data"]
        pd.DataFrame([{"month": x["REPORT_DATE"][:7], "m2_yoy": x["BASIC_CURRENCY_SAME"], "m1_yoy": x["CURRENCY_SAME"]} for x in r]).to_csv(CSV, index=False)
    d = pd.read_csv(CSV); d.index = pd.PeriodIndex(d.month, freq="M"); return (d.m1_yoy - d.m2_yoy).rename("G")


def run(tk, look=3):
    G = money(); px, _ = H.fetch(tk); px = px[px.index <= END]; m = px.resample("ME").last(); r = m.pct_change()
    S = (G - G.shift(look)); sig = {}
    for t in m.index:
        p = t.to_period("M") - 1   # m+1 月尾用 m 月數據
        if p in S.index and np.isfinite(S[p]):
            sig[t] = float(S[p] > 0)
    pos = pd.Series(sig).reindex(m.index).shift(1)   # 下個月先持有
    x = pos * r - TC * pos.diff().abs().fillna(0); ok = (x.index >= START) & pos.notna() & r.notna(); return x[ok], r[ok], pos[ok]


def alpha(x, r):
    b, t = HC.nw(np.column_stack([np.ones(len(x)), r.values]), x.values, lag=3); return float(b[0]), float(t[0])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    X, R, pos = run("^HSCE"); a, t = alpha(X, R); A, B = X.index < SPLIT, X.index >= SPLIT; aA, tA = alpha(X[A], R[A]); aB, tB = alpha(X[B], R[B])
    l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"; a3, t3 = alpha(X[l3], R[l3])
    XE, RE, _ = run("3188.HK"); aE, tE = alpha(XE, RE); X6, R6, _ = run("^HSCE", 6); a6, t6 = alpha(X6, R6)
    c1 = a > 0 and t >= 2.5; c2 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c3 = X[l3].sum() >= R[l3].sum() - 0.02 and X[l12].sum() >= R[l12].sum() - 0.02 and a3 > 0; c4 = aE > 0; c5 = a6 > 0
    ok = c1 and c2 and c3 and c4 and c5
    up, dn = R[pos == 1], R[pos == 0]
    out = ["# #11046：假設 R47 中國 M1−M2 剪刀差擴闊 → 之後一個月中資股", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；G＝M1 按年增速 − M2；m 月數據 m+1 月尾先用；S＝G 3 個月變動 > 0 → 下個月持有國企指數；扣 0.10%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；持倉月佔 {100 * pos.mean():.0f}%；只讀研究，只測一次", "",
           f"- 國企指數下個月：S > 0 之後 {pc(up.mean())}（{len(up)} 個月）、S ≤ 0 之後 {pc(dn.mean())}（{len(dn)} 個月）", "",
           "| 檢驗 | alpha 年化 | t |", "|---|---|---|",
           f"| **全期** | {pc(a * 12)} | {t:+.2f} |", f"| 前半（–2017） | {pc(aA * 12)} | {tA:+.2f} |", f"| 後半（2018 起） | {pc(aB * 12)} | {tB:+.2f} |", f"| 最近 3 年 | {pc(a3 * 12)} | {t3:+.2f} |",
           f"| 3188.HK | {pc(aE * 12)} | {tE:+.2f} |", f"| 回望 6 個月 | {pc(a6 * 12)} | {t6:+.2f} |", "",
           f"- 最近 3 年：策略 {pc(X[l3].sum())}、持有 {pc(R[l3].sum())}；最近 12 個月：策略 {pc(X[l12].sum())}、持有 {pc(R[l12].sum())}",
           f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 近年：{'✓' if c3 else '✗'}；(4) 3188.HK：{'✓' if c4 else '✗'}；(5) 6 個月：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
