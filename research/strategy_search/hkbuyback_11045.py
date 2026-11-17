"""[IDEAS #11045] 假設 R46：港股回購力度——上個月回購佔成交比例最高嘅恒指成分股，下個月跑贏恒指。規格同門檻以 IDEAS 預先登記為準（11-17 12:33 UTC），只測一次。
數據：東方財富數據中心 RPT_HK_BUYBACK（只用 GET、每次請求停 1 秒、唔帶個人資料），快取喺 BB_DIR，唔入 repo；Yahoo 日線。
用法：DIV_DIR=<富途派息快取> BB_DIR=<快取> python3 research/strategy_search/hkbuyback_11045.py → HKBUYBACK_11045.md"""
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
import hdiv_1651 as H        # noqa: E402
import hkpaydate_11007 as P  # noqa: E402  ann()：成分股名單

OUT = os.path.join(HERE, "HKBUYBACK_11045.md")
CACHE = os.environ.get("BB_DIR", "/tmp/hk_buyback")
BASE = "https://datacenter-web.eastmoney.com/api/data/v1/get"
START, END, COST, SPLIT = "2010-01-01", "2026-10-31", 0.0035, "2018-01-01"


def buybacks(code5):
    os.makedirs(CACHE, exist_ok=True); fn = os.path.join(CACHE, f"{code5}.json")
    if not os.path.exists(fn):
        rows, n = [], 1
        while True:
            q = {"reportName": "RPT_HK_BUYBACK", "columns": "SECURITY_CODE,TRADE_DATE,REPO_AMT,CURRENCY", "filter": f'(SECURITY_CODE="{code5}")', "pageSize": "500", "pageNumber": str(n),
                 "sortColumns": "TRADE_DATE", "sortTypes": "1", "source": "WEB", "client": "WEB"}
            r = json.load(urllib.request.urlopen(urllib.request.Request(BASE + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "Mozilla/5.0"}), timeout=60)).get("result") or {}
            rows += r.get("data") or []; time.sleep(1.0)
            if n >= int(r.get("pages") or 1):
                break
            n += 1
        json.dump(rows, open(fn, "w"))
    d = pd.DataFrame(json.load(open(fn)))
    if d.empty:
        return pd.Series(dtype=float)
    d["t"] = pd.to_datetime(d.TRADE_DATE.str[:10]); return d.groupby("t").REPO_AMT.sum().astype(float)


def yahoo_cv(c4):
    H.fetch(c4 + ".HK"); r = json.load(open(f"/tmp/ydiv_{c4}.HK.json"))["chart"]["result"][0]
    day = lambda t: pd.Timestamp(dt.datetime.fromtimestamp(int(t), H.HK).date())  # noqa: E731
    q = r["indicators"]["quote"][0]; d = pd.DataFrame({"c": q["close"], "v": q["volume"]}, index=[day(t) for t in r["timestamp"]]).dropna(); return d[~d.index.duplicated()]


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    codes = sorted(set(P.ann().code.str[-5:])); hsi, _ = H.fetch("^HSI"); hsi = hsi[hsi.index <= END]
    me = hsi.groupby(hsi.index.to_period("M")).tail(1).index; me = me[me >= pd.Timestamp(START) - pd.offsets.MonthEnd(1)]
    B, R, R5 = {}, {}, {}
    for c5 in codes:
        try:
            cv = yahoo_cv(c5[-4:])
        except Exception as exc:  # noqa: BLE001
            print("冇價", c5, str(exc)[:50]); continue
        bb = buybacks(c5); cv = cv[cv.index <= END]; tv = (cv.c * cv.v).groupby(cv.index.to_period("M")).sum()
        ba = bb.groupby(bb.index.to_period("M")).sum() if len(bb) else pd.Series(dtype=float)
        b, r, r5 = {}, {}, {}
        for i in range(len(me) - 1):
            t0, t1 = me[i], me[i + 1]; p = t0.to_period("M")
            if t0 < pd.Timestamp("2009-12-01") or tv.get(p, 0) <= 0:
                continue
            b[t0] = float(ba.get(p, 0.0)) / float(tv[p])
            k0, k1 = cv.index.searchsorted(t0, side="right") - 1, cv.index.searchsorted(t1, side="right") - 1
            if k0 < 0 or k1 >= len(cv) or cv.index[k0] < t0 - pd.Timedelta(days=7):
                continue
            h0, h1 = hsi.asof(cv.index[k0]), hsi.asof(cv.index[k1]); r[t0] = cv.c.iloc[k1] / cv.c.iloc[k0] - 1 - (h1 / h0 - 1)
            if k0 + 5 < k1:
                r5[t0] = cv.c.iloc[k1] / cv.c.iloc[k0 + 5] - 1 - (h1 / hsi.asof(cv.index[k0 + 5]) - 1)
        B[c5], R[c5], R5[c5] = pd.Series(b), pd.Series(r), pd.Series(r5)
    B, R, R5 = pd.DataFrame(B), pd.DataFrame(R).clip(-0.6, 0.6), pd.DataFrame(R5).clip(-0.6, 0.6)
    top, none_, top5, ntop = {}, {}, {}, {}
    for t in B.index:
        bt = B.loc[t].dropna(); rt = R.loc[t].dropna() if t in R.index else pd.Series(dtype=float); pos = bt[bt > 0]
        if len(pos) < 3 or rt.empty:
            continue
        k = max(3, len(pos) // 3); sel = [c for c in pos.nlargest(k).index if c in rt.index]; nb = [c for c in bt[bt == 0].index if c in rt.index]
        if sel:
            top[t] = rt[sel].mean() - COST; ntop[t] = len(sel)
            r5t = R5.loc[t].dropna() if t in R5.index else pd.Series(dtype=float); s5 = [c for c in sel if c in r5t.index]
            if s5:
                top5[t] = r5t[s5].mean() - COST
        if nb:
            none_[t] = rt[nb].mean()
    X, N, X5 = pd.Series(top).sort_index(), pd.Series(none_).sort_index(), pd.Series(top5).sort_index()
    X = X[X.index >= pd.Timestamp(START) - pd.offsets.MonthEnd(1)]; a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-10-31"], X[X.index >= "2025-10-31"]
    D = (X + COST - N).dropna()
    c1 = X.mean() > 0 and ts(X) >= 2.5; c2 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean(); c3 = l3.sum() > 0 and l12.sum() > 0; c4 = D.mean() > 0 and ts(D) >= 2.0; c5 = X5.mean() > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11045：假設 R46 港股回購力度 → 下個月跑贏恒指", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；東方財富港股每日回購＋Yahoo 日線；恒指成分股（而家名單）{B.shape[1]} 隻；B＝當月回購金額 ÷ 當月成交金額；做多 B 最高三分一（平均 {np.mean(list(ntop.values())):.1f} 隻），對比恒指；扣每月 0.35%；只讀研究，只測一次", "",
           "| 組 | 月數 | 每月淨超額 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**B 最高三分一（淨）**", X), ("前半（–2017）", a), ("後半（2018 起）", b), ("最近 3 年", l3), ("最近 12 個月", l12), ("當月冇回購嘅成分股（未扣成本）", N), ("最高三分一 − 冇回購（未扣成本）", D), ("遲 5 日入場（淨）", X5)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {pc(x.sum())} |")
    out += ["", f"- (1) 淨 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 減冇回購組 t ≥ 2：{'✓' if c4 else '✗'}；(5) 遲 5 日：{'✓' if c5 else '✗'}",
            "- 按年淨合計：" + "、".join(f"{y} {pc(g.sum())}" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
