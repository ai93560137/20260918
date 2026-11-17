"""[IDEAS #11048] 假設 R49：美國實時預扣入息稅加速 → 之後一個月美股偏強、美債偏弱。規格同門檻以 IDEAS 預先登記為準（11-17 12:26 UTC），只測一次。
數據：財政部公開 API（只用 GET）→ research/macro_data/ust_dts_withheld_daily.csv；Yahoo 日線。
用法：python3 research/strategy_search/taxwh_11048.py [--fetch] → TAXWH_11048.md"""
import argparse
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
import hdiv_1651 as H     # noqa: E402
import hkctrl_1661 as HC  # noqa: E402
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "TAXWH_11048.md")
CSV = os.path.join(HERE, "..", "macro_data", "ust_dts_withheld_daily.csv")
BASE = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/"
START, END, TC, SPLIT = "2007-01-01", "2026-10-31", 0.0002, "2017-01-01"


def pages(table, flt, fields):
    rows, n = [], 1
    while True:
        q = {"filter": flt, "fields": fields, "sort": "record_date", "page[size]": 10000, "page[number]": n}
        d = json.loads(urllib.request.urlopen(urllib.request.Request(BASE + table + "?" + urllib.parse.urlencode(q, safe=":(),"), headers={"User-Agent": "research-fetch"}), timeout=120).read())
        rows += d["data"]; time.sleep(1)
        if n >= int(d["meta"]["total-pages"]):
            break
        n += 1
    return rows


def fetch():
    a = pages("federal_tax_deposits", "tax_deposit_type:eq:Withheld Income and Employment Taxes", "record_date,tax_deposit_type,tax_deposit_today_amt")
    b = pages("deposits_withdrawals_operating_cash", "transaction_catg:eq:Taxes - Withheld Individual/FICA", "record_date,transaction_type,transaction_catg,transaction_today_amt")
    A = pd.DataFrame(a); A["amt"] = pd.to_numeric(A.tax_deposit_today_amt, errors="coerce"); A = A.groupby("record_date").amt.sum()
    B = pd.DataFrame(b); B = B[B.transaction_type == "Deposits"]; B["amt"] = pd.to_numeric(B.transaction_today_amt, errors="coerce"); B = B.groupby("record_date").amt.sum()
    ov = A.index.intersection(B.index); print("舊表", len(A), A.index.min(), A.index.max(), "；新表", len(B), B.index.min(), B.index.max(), "；重疊", len(ov))
    if len(ov):
        print("重疊日子 舊/新：", (A[ov] / B[ov]).describe().round(3).to_dict())
    S = pd.concat([A[A.index < B.index.min()], B]).sort_index()
    pd.DataFrame({"record_date": S.index, "withheld_mn": S.values}).to_csv(CSV, index=False); print(len(S), "日 →", CSV)


def signal():
    w = pd.read_csv(CSV, parse_dates=["record_date"]).set_index("record_date").withheld_mn.dropna(); w = w[w > 0]
    def win(t):
        x = w[w.index <= t].iloc[-21:]; return float(x.sum()) if len(x) == 21 else np.nan
    return w, win


def monthly(tk):
    px, dv = H.fetch(tk); r = (px + dv.reindex(px.index).fillna(0)) / px.shift(1) - 1; eq = (1 + r.fillna(0)).cumprod(); eq = eq[eq.index <= END]
    return eq.resample("ME").last().pct_change(), eq


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    w, win = signal(); rm, eq = monthly("SPY"); zn = PM.series("ZN=F"); zn = zn[zn.index <= END].resample("ME").last().pct_change(fill_method=None)
    days = eq.index; me = eq.groupby(eq.index.to_period("M")).tail(1).index; Y = {}
    for t in me:
        k = days.get_loc(t) - 2
        if k < 0:
            continue
        t2 = days[k]; a, b = win(t2), win(t2 - pd.Timedelta(days=364))
        if np.isfinite(a) and np.isfinite(b) and b > 0:
            Y[t.to_period("M").to_timestamp("M")] = a / b - 1
    Y = pd.Series(Y).sort_index(); S = Y - Y.shift(3); med = Y.rolling(36, min_periods=36).median()
    def strat(sig):
        pos = sig.reindex(rm.index).shift(1); x = pos * rm - TC * pos.diff().abs().fillna(0); ok = (x.index >= START) & pos.notna() & rm.notna(); return x[ok], rm[ok], pos[ok]
    X, R, pos = strat((S > 0).astype(float).where(S.notna())); b, t = HC.nw(np.column_stack([np.ones(len(X)), R.values]), X.values, lag=3)
    def al(m):
        bb, tt = HC.nw(np.column_stack([np.ones(int(m.sum())), R[m].values]), X[m].values, lag=3); return float(bb[0]), float(tt[0])
    aA, tA = al(X.index < SPLIT); aB, tB = al(X.index >= SPLIT); l3, l12 = X.index >= "2023-11-01", X.index >= "2025-11-01"; a3, t3 = al(l3)
    zp = zn.reindex(pos.index); zu, zd = zp[pos == 1].mean(), zp[pos == 0].mean()
    XY, RY, _ = strat((Y > med).astype(float).where(med.notna())); bY, tY = HC.nw(np.column_stack([np.ones(len(XY)), RY.values]), XY.values, lag=3)
    c1 = b[0] > 0 and t[0] >= 2.5; c2 = aA > 0 and aB > 0 and aB >= 0.8 * aA; c3 = X[l3].sum() >= R[l3].sum() - 0.03 and X[l12].sum() >= R[l12].sum() - 0.03 and a3 > 0; c4 = zu < zd; c5 = bY[0] > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11048：假設 R49 美國實時預扣入息稅加速 → 之後一個月美股", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；財政部每日報表預扣稅；Y＝21 個營業日合計按年增長；S＝Y 3 個月變動；S > 0 → 下個月持有 SPY；扣 0.02%；{X.index[0]:%Y-%m}–{X.index[-1]:%Y-%m}；持倉月佔 {100 * pos.mean():.0f}%；只讀研究，只測一次", "",
           "| 檢驗 | alpha 年化 | t |", "|---|---|---|",
           f"| **全期** | {pc(b[0] * 12)} | {t[0]:+.2f} |", f"| 前半（–2016） | {pc(aA * 12)} | {tA:+.2f} |", f"| 後半（2017 起） | {pc(aB * 12)} | {tB:+.2f} |", f"| 最近 3 年 | {pc(a3 * 12)} | {t3:+.2f} |", f"| 用 Y 水平（> 36 個月中位數） | {pc(bY[0] * 12)} | {tY[0]:+.2f} |", "",
           f"- SPY 下個月：S > 0 之後 {pc(R[pos == 1].mean())}（{int((pos == 1).sum())} 個月）、S ≤ 0 之後 {pc(R[pos == 0].mean())}（{int((pos == 0).sum())} 個月）",
           f"- ZN 下個月：S > 0 之後 {pc(zu)}、S ≤ 0 之後 {pc(zd)}",
           f"- 最近 3 年：策略 {pc(X[l3].sum())}、持有 {pc(R[l3].sum())}；最近 12 個月：策略 {pc(X[l12].sum())}、持有 {pc(R[l12].sum())}",
           f"- (1) alpha t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 近年：{'✓' if c3 else '✗'}；(4) ZN 方向：{'✓' if c4 else '✗'}；(5) Y 水平版：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--fetch", action="store_true")
    fetch() if ap.parse_args().fetch else main()
