"""[IDEAS #11076] 假設 R77：中國信貸脈衝改善 → 之後一個月銅價偏強。規格同門檻以 IDEAS 預先登記為準（11-17 13:13 UTC），只測一次。
數據：東方財富 RPT_ECONOMY_RMB_LOAN → research/macro_data/eastmoney_cn_new_loans.csv；Yahoo／FRED 日線。
用法：python3 research/strategy_search/cncredit_11076.py → CNCREDIT_11076.md"""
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
import cnpmi_11055 as CP  # noqa: E402  mret()、run()、alpha()
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "CNCREDIT_11076.md")
CSV = os.path.join(HERE, "..", "macro_data", "eastmoney_cn_new_loans.csv")
START, END, SPLIT = "2010-01-01", "2026-10-31", "2018-01-01"


def loans():
    if not os.path.exists(CSV):
        q = {"reportName": "RPT_ECONOMY_RMB_LOAN", "columns": "REPORT_DATE,RMB_LOAN", "pageSize": "500", "pageNumber": "1", "source": "WEB", "client": "WEB", "sortColumns": "REPORT_DATE", "sortTypes": "1"}
        r = json.load(urllib.request.urlopen(urllib.request.Request("https://datacenter-web.eastmoney.com/api/data/v1/get?" + urllib.parse.urlencode(q), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["result"]["data"]
        pd.DataFrame([{"month": x["REPORT_DATE"][:7], "new_rmb_loans_100mn": x["RMB_LOAN"]} for x in r]).to_csv(CSV, index=False)
    d = pd.read_csv(CSV); d.index = pd.PeriodIndex(d.month, freq="M").to_timestamp("M"); return d.new_rmb_loans_100mn.astype(float)


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    L = loans(); s12 = L.rolling(12).sum(); CI = s12 - s12.shift(12); S = (CI - CI.shift(3)).shift(1)   # m 月數據 m+1 月尾先用
    on = (S > 0).astype(float).where(S.notna()); CP.START, CP.END = START, END
    cu = CP.mret(PM.series("HG=F")); X, R, pos = CP.run(cu, on); a, t = CP.alpha(X, R)
    A, B = X.index < SPLIT, X.index >= SPLIT; aA, tA = CP.alpha(X[A], R[A]); aB, tB = CP.alpha(X[B], R[B]); l3 = X.index >= "2023-11-01"; a3, t3 = CP.alpha(X[l3], R[l3])
    aud = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_DEXUSAL.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); aud.index = pd.to_datetime(aud.index)
    cross = {}
    for nm, r in (("澳元", CP.mret(aud)), ("國企指數", CP.mret(PM.series("^HSCE")))):
        sg = on.reindex(r.index).shift(1); ok = (r.index >= START) & sg.notna() & r.notna(); cross[nm] = (r[ok & (sg == 1)].mean(), r[ok & (sg == 0)].mean())
    c1 = a > 0 and t >= 2.5; c2 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c3 = a3 > 0; c4 = all(u > d for u, d in cross.values()); ok_ = c1 and c2 and c3 and c4
    out = ["# #11076：假設 R77 中國信貸脈衝改善 → 之後一個月銅價", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；CI＝12 個月新增人民幣貸款按年變化；S＝CI 3 個月變動（m 月數據 m+1 月尾先用）；S > 0 持有銅；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；持倉月佔 {100 * pos.mean():.0f}%；只讀研究，只測一次", "",
           "| 檢驗 | alpha 年化 | t |", "|---|---|---|",
           f"| **銅全期** | {pc(a * 12)} | {t:+.2f} |", f"| 前半（–2017） | {pc(aA * 12)} | {tA:+.2f} |", f"| 後半（2018 起） | {pc(aB * 12)} | {tB:+.2f} |", f"| 最近 3 年 | {pc(a3 * 12)} | {t3:+.2f} |", ""]
    out += [f"- {k}：S > 0 之後下個月 {pc(u)}、S ≤ 0 之後 {pc(d)}" for k, (u, d) in cross.items()]
    out += [f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 近 3 年：{'✓' if c3 else '✗'}；(4) 澳元同國企：{'✓' if c4 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok_ else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
