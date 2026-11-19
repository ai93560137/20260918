"""[IDEAS #11047] 假設 R48：比特幣波幅風險溢價（DVOL − 實際波幅）→ 之後一週 BTC。規格同門檻以 IDEAS 預先登記為準（11-17 12:25 UTC），只測一次。
數據：Deribit 公開 API get_volatility_index_data（每日）→ research/macro_data/deribit_dvol_<CCY>.csv；Yahoo 日線。
用法：python3 research/strategy_search/btcvrp_11047.py [--fetch] → BTCVRP_11047.md"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import direction_1445 as DR  # noqa: E402
import hkctrl_1661 as HC     # noqa: E402

OUT = os.path.join(HERE, "BTCVRP_11047.md")
LOCAL = os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data")   # 11-17：條款未核實／有版權嘅數據只放本機、唔入 repo
MD = os.path.join(HERE, "..", "macro_data")
COST, SPLIT, END = 0.0012, "2024-07-01", "2026-10-26"


def fetch(ccy):
    rows, end = [], int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
    while True:
        url = f"https://www.deribit.com/api/v2/public/get_volatility_index_data?currency={ccy}&start_timestamp=1577836800000&end_timestamp={end}&resolution=86400"
        r = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research"}), timeout=60).read())["result"]
        rows += r["data"]; time.sleep(0.5)
        if not r.get("continuation") or not r["data"]:
            break
        end = r["continuation"]
    d = pd.DataFrame(rows, columns=["ms", "o", "h", "l", "c"]).drop_duplicates("ms").sort_values("ms"); d["date"] = pd.to_datetime(d.ms, unit="ms").dt.normalize()
    fn = os.path.join(LOCAL, f"deribit_dvol_{ccy}.csv"); d[["date", "c"]].rename(columns={"c": "dvol"}).to_csv(fn, index=False); print(ccy, len(d), d.date.iloc[0].date(), d.date.iloc[-1].date(), "→", fn)


def weekly(ccy, tk):
    v = pd.read_csv(os.path.join(LOCAL, f"deribit_dvol_{ccy}.csv"), parse_dates=["date"]).set_index("date").dvol
    t, c = DR.load(tk); px = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize()); px = px[~px.index.duplicated()].sort_index()
    rv = px.pct_change().rolling(30).std() * np.sqrt(365) * 100; vrp = (v - rv.reindex(v.index)).dropna(); rows = []
    for m in pd.date_range("2021-01-04", END, freq="W-MON"):
        d1 = m - pd.Timedelta(days=1); hist = vrp[(vrp.index < d1) & (vrp.index >= d1 - pd.Timedelta(days=365))]
        if d1 not in vrp.index or len(hist) < 300:
            continue
        p0, p1 = px.asof(m), px.asof(m + pd.Timedelta(days=7))
        if np.isnan(p0) or np.isnan(p1):
            continue
        rows.append((m, float((hist < vrp[d1]).mean()), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "p", "r"]).set_index("d")


def slope(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.p.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    B = weekly("BTC", "BTC-USD"); E = weekly("ETH", "ETH-USD")
    b, t = slope(B); A, Bb = B[B.index < SPLIT], B[B.index >= SPLIT]; ba, ta = slope(A); bb, tb = slope(Bb); be, te = slope(E)
    pos = (B.p >= 0.5).astype(float); X = pos * B.r - COST * pos.diff().abs().fillna(pos.iloc[0])
    al, tal = HC.nw(np.column_stack([np.ones(len(X)), B.r.values]), X.values, lag=4)
    l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    c1 = b > 0 and t >= 2.5; c2 = al[0] > 0; c3 = ba > 0 and bb > 0 and bb >= 0.8 * ba; c4 = l3.sum() > 0 and l12.sum() > 0; c5 = be > 0
    ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11047：假設 R48 比特幣波幅風險溢價（DVOL − 實際波幅）→ 之後一週", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Deribit DVOL＋Yahoo BTC-USD／ETH-USD；每週一取樣 {len(B)} 週（{B.index[0]:%Y-%m}–{B.index[-1]:%Y-%m}）；p＝VRP 喺之前 365 日百分位；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（p 由 0 到 1 嘅 7 日回報差） | NW t |", "|---|---|---|",
           f"| **BTC 全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2024-06） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2024-07 起） | {pc(bb)} | {tb:+.2f} |", f"| ETH | {pc(be)} | {te:+.2f} |", "",
           f"- 交易版（p ≥ 0.5 持有 7 日，扣 0.12%）：持倉週佔 {100 * pos.mean():.0f}%；每週平均 {pc(X.mean())}；對持有 alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 {pc(l3.sum())}（持有 {pc(B.r[B.index >= '2023-11-01'].sum())}）；最近 12 個月 {pc(l12.sum())}（持有 {pc(B.r[B.index >= '2025-11-01'].sum())}）",
           f"- (1) 斜率 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近年：{'✓' if c4 else '✗'}；(5) ETH：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--fetch", action="store_true")
    if ap.parse_args().fetch:
        fetch("BTC"); fetch("ETH")
    else:
        main()
