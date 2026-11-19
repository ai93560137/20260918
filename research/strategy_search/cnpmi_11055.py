"""[IDEAS #11055] 假設 R56：中國官方製造業 PMI 改善 → 之後一個月銅價偏強。規格同門檻以 IDEAS 預先登記為準（11-17 12:39 UTC），只測一次。
數據：東方財富 RPT_ECONOMY_PMI → research/macro_data/eastmoney_cn_pmi.csv；Yahoo／FRED 日線（用 premia_1453.series 完整歷史）。
用法：python3 research/strategy_search/cnpmi_11055.py → CNPMI_11055.md"""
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
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "CNPMI_11055.md")
CSV = os.path.join(HERE, "..", "macro_data", "eastmoney_cn_pmi.csv")
BASE = "https://datacenter-web.eastmoney.com/api/data/v1/get"
START, END, TC, SPLIT = "2008-06-01", "2026-10-31", 0.0005, "2017-01-01"


def pmi():
    if not os.path.exists(CSV):
        q = {"reportName": "RPT_ECONOMY_PMI", "columns": "REPORT_DATE,MAKE_INDEX,NMAKE_INDEX", "pageSize": "500", "pageNumber": "1", "source": "WEB", "client": "WEB", "sortColumns": "REPORT_DATE", "sortTypes": "1"}
        r = json.load(urllib.request.urlopen(urllib.request.Request(BASE + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["result"]["data"]
        pd.DataFrame([{"month": x["REPORT_DATE"][:7], "mfg_pmi": x["MAKE_INDEX"], "nonmfg_pmi": x["NMAKE_INDEX"]} for x in r]).to_csv(CSV, index=False)
    d = pd.read_csv(CSV); d.index = pd.PeriodIndex(d.month, freq="M").to_timestamp("M"); return d.mfg_pmi


def mret(s):
    s = s[s.index <= END]; return s.resample("ME").last().pct_change(fill_method=None)


def run(r, on):
    pos = on.reindex(r.index).shift(1); x = pos * r - TC * pos.diff().abs().fillna(0); ok = (x.index >= START) & pos.notna() & r.notna(); return x[ok], r[ok], pos[ok]


def alpha(x, r):
    b, t = HC.nw(np.column_stack([np.ones(len(x)), r.values]), x.values, lag=3); return float(b[0]), float(t[0])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    P = pmi(); S = P - P.shift(3); on = (S > 0).astype(float).where(S.notna())
    cu = mret(PM.series("HG=F")); X, R, pos = run(cu, on); a, t = alpha(X, R)
    A, B = X.index < SPLIT, X.index >= SPLIT; aA, tA = alpha(X[A], R[A]); aB, tB = alpha(X[B], R[B]); l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"; a3, t3 = alpha(X[l3], R[l3])
    aud = pd.read_csv(os.path.join(HERE, "..", "macro_data", "fred_DEXUSAL.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); aud.index = pd.to_datetime(aud.index)
    cross = {}
    for nm, r in (("澳元", mret(aud)), ("國企指數", mret(PM.series("^HSCE")))):
        sig = on.reindex(r.index).shift(1); ok = (r.index >= START) & sig.notna() & r.notna(); cross[nm] = (r[ok & (sig == 1)].mean(), r[ok & (sig == 0)].mean())
    XL, RL, _ = run(cu, (P > 50).astype(float)); aL, tL = alpha(XL, RL)
    c1 = a > 0 and t >= 2.5; c2 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c3 = X[l3].sum() >= R[l3].sum() - 0.03 and X[l12].sum() >= R[l12].sum() - 0.03 and a3 > 0
    c4 = all(u > d for u, d in cross.values()); c5 = aL > 0; ok_ = c1 and c2 and c3 and c4 and c5
    out = ["# #11055：假設 R56 中國官方製造業 PMI 改善 → 之後一個月銅價", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；S＝PMI 3 個月變動；S > 0 → 下個月持有銅（HG=F）；扣 0.05%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；持倉月佔 {100 * pos.mean():.0f}%；只讀研究，只測一次", "",
           f"- 銅下個月：S > 0 之後 {pc(R[pos == 1].mean())}（{int((pos == 1).sum())} 個月）、S ≤ 0 之後 {pc(R[pos == 0].mean())}（{int((pos == 0).sum())} 個月）", "",
           "| 檢驗 | alpha 年化 | t |", "|---|---|---|",
           f"| **全期** | {pc(a * 12)} | {t:+.2f} |", f"| 前半（–2016） | {pc(aA * 12)} | {tA:+.2f} |", f"| 後半（2017 起） | {pc(aB * 12)} | {tB:+.2f} |", f"| 最近 3 年 | {pc(a3 * 12)} | {t3:+.2f} |", f"| PMI 水平 > 50 版 | {pc(aL * 12)} | {tL:+.2f} |", ""]
    out += [f"- {k}：S > 0 之後下個月 {pc(u)}、S ≤ 0 之後 {pc(d)}" for k, (u, d) in cross.items()]
    out += [f"- 最近 3 年：策略 {pc(X[l3].sum())}、持有 {pc(R[l3].sum())}；最近 12 個月：策略 {pc(X[l12].sum())}、持有 {pc(R[l12].sum())}",
            f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 近年：{'✓' if c3 else '✗'}；(4) 澳元同國企：{'✓' if c4 else '✗'}；(5) 水平版：{'✓' if c5 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if ok_ else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
