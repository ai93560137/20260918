"""[IDEAS #11034] 假設 R35：美債拍賣需求強弱 → 拍賣後 3 日債價漂移。規格同門檻以 IDEAS 預先登記為準（11-17 12:50 UTC），只測一次。
用法：python3 research/strategy_search/aucdemand_11034.py → AUCDEMAND_11034.md（拍賣記錄由 api.fiscaldata.treasury.gov 公開 API 讀，快取喺 UST_DIR）"""
import datetime as dt
import os
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premia_1453 as PM  # noqa: E402

OUT = os.path.join(HERE, "AUCDEMAND_11034.md")
CACHE = os.environ.get("UST_DIR", "/tmp/ust_auc")
URL = ("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?fields=auction_date,security_type,security_term,reopening,offering_amt,"
       "bid_to_cover_ratio,high_yield,total_accepted,primary_dealer_accepted,indirect_bidder_accepted,direct_bidder_accepted,soma_accepted,inflation_index_security,floating_rate"
       "&filter=security_type:in:(Note,Bond),auction_date:gte:2003-01-01&sort=auction_date&page%5Bsize%5D=10000&format=csv")
START, END, COST, HOLD, SPLIT = "2009-07-01", "2026-10-31", 0.0003, 3, "2018-01-01"


def auctions():
    os.makedirs(CACHE, exist_ok=True); fn = os.path.join(CACHE, "auc2.csv")
    if not os.path.exists(fn) or os.path.getsize(fn) < 10000:
        subprocess.run(["curl", "-s", "-m", "120", "-A", "research-fetch", "-o", fn, URL], check=True)
    d = pd.read_csv(fn, na_values=["null"], parse_dates=["auction_date"])
    d = d[(d.inflation_index_security != "Yes") & (d.floating_rate != "Yes")]   # 11-17 修正：第一次跑冇剔走通脹掛鈎債（TIPS），10 年組多咗約 100 次；剔走後重跑，門檻冇改
    def grp(t):
        y = int(t.split("-Year")[0]) + (1 if "Month" in t else 0) if "-Year" in t else 0
        return {7: "7 年", 10: "10 年", 30: "30 年"}.get(y)
    d["g"] = d.security_term.map(grp); d = d.dropna(subset=["g", "primary_dealer_accepted", "total_accepted"]).sort_values("auction_date")
    d["D"] = d.primary_dealer_accepted / (d.total_accepted - d.soma_accepted.fillna(0))
    d["S"] = d.D - d.groupby("g").D.transform(lambda x: x.rolling(6, min_periods=6).mean().shift(1))
    d["B"] = -(d.bid_to_cover_ratio - d.groupby("g").bid_to_cover_ratio.transform(lambda x: x.rolling(6, min_periods=6).mean().shift(1)))   # 正＝需求弱
    return d[(d.auction_date >= START) & (d.auction_date <= END)].dropna(subset=["S"])


def mt(x, key):
    g = x.groupby(key).sum(); return float(g.mean() / g.std(ddof=1) * np.sqrt(len(g))) if len(g) > 8 and g.std() > 0 else float("nan")


def run(A, zn, col, lag=0):
    idx = zn.index; rows = {}
    for _, e in A.iterrows():
        k = idx.searchsorted(e.auction_date) + lag
        if k + HOLD >= len(idx) or (idx[k] - e.auction_date).days > 4 + lag or e[col] == 0 or not np.isfinite(e[col]):
            continue
        rows[(e.auction_date, e.g)] = (-np.sign(e[col]) * (zn.iloc[k + HOLD] / zn.iloc[k] - 1) - COST, abs(e[col]))
    R = pd.DataFrame(rows, index=["x", "a"]).T; R.index = pd.DatetimeIndex([i[0] for i in R.index]); return R


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    A = auctions(); zn = PM.series("ZN=F"); zn = zn[zn.index <= END]
    R = run(A, zn, "S"); X = R.x; mk = X.index.to_period("M"); a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    big = R.x[R.a >= R.a.median()]; X1 = run(A, zn, "S", 1).x; XB = run(A, zn, "B").x
    c1 = X.mean() > 0 and mt(X, mk) >= 2.5; c2 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean(); c3 = l3.sum() > 0 and l12.sum() > 0
    c4 = big.mean() > X.mean(); c5 = X1.mean() > 0; c6 = XB.mean() > 0; ok = c1 and c2 and c3 and c4 and c5 and c6
    out = ["# #11034：假設 R35 美債拍賣需求強弱 → 拍賣後 3 日債價漂移", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；7／10／30 年附息國債拍賣 {len(X)} 次；D＝一級交易商獲配比例，S＝D 減同組之前 6 次平均；S > 0 沽 ZN、S < 0 買，拍賣日收市入、持 {HOLD} 日；扣 0.03%；{START[:7]}–{END[:7]}；只讀研究，只測一次", "",
           "| 組 | 次數 | 每次淨 | 按月聚合 t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**全期**", X), ("前半（–2017）", a), ("後半（2018 起）", b), ("最近 3 年", l3), ("最近 12 個月", l12), ("驚喜最大一半", big), ("遲一日入場", X1), ("用投標倍數驚喜", XB)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {mt(x, x.index.to_period('M')):+.2f} | {100 * (x > 0).mean():.0f}% | {pc(x.sum())} |")
    for g in ("7 年", "10 年", "30 年"):
        Ag = A[A.g == g]; xg = run(Ag, zn, "S").x; out.append(f"| 只報：{g} | {len(xg)} | {pc(xg.mean())} | {mt(xg, xg.index.to_period('M')):+.2f} | {100 * (xg > 0).mean():.0f}% | {pc(xg.sum())} |")
    out += ["", f"- (1) 淨 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 劑量：{'✓' if c4 else '✗'}；(5) 遲一日同號：{'✓' if c5 else '✗'}；(6) 投標倍數一致：{'✓' if c6 else '✗'}",
            "- 按年淨合計：" + "、".join(f"{y} {pc(g.sum())}（{len(g)}）" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
