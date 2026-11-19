"""[IDEAS #11015] 假設 R16：比特幣永續合約資金費率極端 → 之後一週反轉。規格同門檻以 IDEAS 預先登記為準（11-16 23:10 UTC），只測一次。
資金費率來源：原定 Binance（回 451 地區限制，冇繞過）；BitMEX（CloudFront 403，冇繞過）；11-17 改用 Deribit 公開
/api/v2/public/get_funding_rate_history（BTC-PERPETUAL、ETH-PERPETUAL 每小時 interest_1h；總指揮 11-17 批主機），加總成每日。
用法：
  python3 research/strategy_search/btcfund_11015.py --fetch   # → research/macro_data/deribit_funding_<SYM>.csv（每日合計）
  python3 research/strategy_search/btcfund_11015.py           # → BTCFUND_11015.md"""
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
import direction_1445 as DR  # noqa: E402  Yahoo 日線
import hkctrl_1661 as HC     # noqa: E402  Newey-West

OUT = os.path.join(HERE, "BTCFUND_11015.md")
LOCAL = os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data")   # 11-17：條款未核實／有版權嘅數據只放本機、唔入 repo
MD = os.path.join(HERE, "..", "macro_data")
COST = 0.0012
SPLIT = "2023-10-01"


def fetch(sym):
    rows, start = [], "2016-01-01T00:00:00Z"
    while True:
        url = f"https://www.bitmex.com/api/v1/funding?symbol={sym}&count=500&reverse=false&startTime={start}"
        req = urllib.request.Request(url, headers={"User-Agent": "research"})
        data = json.loads(urllib.request.urlopen(req, timeout=30).read())
        if not data:
            break
        rows += [(d["timestamp"], d["fundingRate"]) for d in data]
        last = pd.Timestamp(data[-1]["timestamp"]) + pd.Timedelta(seconds=1)
        if len(data) < 500 or last > pd.Timestamp.now(tz="UTC"):
            break
        start = last.strftime("%Y-%m-%dT%H:%M:%S.000Z"); time.sleep(1.2)
    df = pd.DataFrame(rows, columns=["timestamp", "rate"]).drop_duplicates("timestamp")
    fn = os.path.join(MD, f"bitmex_funding_{sym}.csv"); df.to_csv(fn, index=False); print(sym, len(df), df.timestamp.iloc[0], df.timestamp.iloc[-1], "→", fn)


def fetch_deribit(inst):
    """每次最多拎 30 日（每小時 720 筆），由 2018-08 行到而家；每次停 0.5 秒。存每日合計。"""
    rows, t0, now = [], pd.Timestamp("2018-08-01", tz="UTC"), pd.Timestamp.now(tz="UTC")
    while t0 < now:
        t1 = min(t0 + pd.Timedelta(days=30), now)
        url = f"https://www.deribit.com/api/v2/public/get_funding_rate_history?instrument_name={inst}&start_timestamp={int(t0.timestamp() * 1000)}&end_timestamp={int(t1.timestamp() * 1000)}"
        data = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research"}), timeout=60).read())["result"]
        rows += [(d["timestamp"], d["interest_1h"]) for d in data]; t0 = t1; time.sleep(0.5)
    df = pd.DataFrame(rows, columns=["ms", "rate"]).drop_duplicates("ms"); df["date"] = pd.to_datetime(df.ms, unit="ms").dt.normalize()
    out = df.groupby("date").rate.sum().reset_index(); out.columns = ["timestamp", "rate"]
    fn = os.path.join(LOCAL, f"deribit_funding_{inst}.csv"); out.to_csv(fn, index=False); print(inst, len(df), "小時 →", len(out), "日", out.timestamp.iloc[0].date(), out.timestamp.iloc[-1].date(), "→", fn)


def weekly(sym_f, tk):
    f = pd.read_csv(os.path.join(LOCAL, f"deribit_funding_{sym_f}.csv"), parse_dates=["timestamp"]).set_index("timestamp").rate
    f.index = f.index.tz_convert(None) if f.index.tz is not None else f.index
    fd = f.resample("D").sum(min_count=1).fillna(0)
    f7 = fd.rolling(7).sum()                                  # 每日滾動 7 日總和
    t, c = DR.load(tk); px = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize())
    px = px[~px.index.duplicated()].sort_index()
    mondays = pd.date_range("2016-01-04", "2026-10-26", freq="W-MON"); rows = []
    for m in mondays:
        hist = f7[(f7.index < m) & (f7.index >= m - pd.Timedelta(days=365))].dropna()
        if len(hist) < 300 or (m - pd.Timedelta(days=1)) not in f7.index:
            continue
        cur = f7.loc[m - pd.Timedelta(days=1)]               # 之前 7 日（到星期日）總和
        z = (hist < cur).mean()
        p0, p1 = px.asof(m), px.asof(m + pd.Timedelta(days=7))
        if np.isnan(p0) or np.isnan(p1):
            continue
        rows.append((m, z, p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "z", "r"]).set_index("d")


def ts(x):
    x = pd.Series(x).dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def slope(W):
    X = np.column_stack([np.ones(len(W)), W.z.values]); b, t = HC.nw(X, W.r.values, lag=4); return b[1], t[1]


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    B = weekly("BTC-PERPETUAL", "BTC-USD"); E = weekly("ETH-PERPETUAL", "ETH-USD")
    B_all = B[B.index <= "2026-10-26"]; E = E[E.index >= "2020-09-01"]
    B = B_all[B_all.index >= "2020-09-01"]          # 照登記樣本（原 Binance 可用期）；2016–2020 只報
    pre = B_all[B_all.index < "2020-09-01"]; bp_, tp_ = slope(pre) if len(pre) > 30 else (float("nan"), float("nan"))
    b, t = slope(B); ba, ta = slope(B[B.index < SPLIT]); bb, tb = slope(B[B.index >= SPLIT]); be, te = slope(E)
    pos = np.where(B.z >= 0.9, -1, np.where(B.z <= 0.1, 1, 0)); T = pd.Series(pos * B.r.values, index=B.index)[pos != 0] - COST
    l3, l12 = T[T.index >= "2023-11-01"], T[T.index >= "2025-11-01"]
    c1 = b < 0 and t <= -2.5; c2 = T.mean() > 0 and ts(T) >= 2.0 and l3.sum() > 0 and l12.sum() > 0
    c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = be < 0
    ok = c1 and c2 and c3 and c4
    out = ["# #11015：假設 R16 比特幣資金費率極端 → 之後一週反轉", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Deribit 每小時資金費率加總（BTC-PERPETUAL／ETH-PERPETUAL）＋Yahoo BTC-USD／ETH-USD；每週一取樣 {len(B)} 週（{B.index[0]:%Y-%m}–{B.index[-1]:%Y-%m}）；z＝7 日資金費率總和喺之前 365 日嘅百分位；只讀研究，只測一次", "",
           "| 檢驗 | 斜率 | NW t |", "|---|---|---|",
           f"| BTC 全期 | {b:+.4f} | {t:+.2f} |", f"| BTC 前半（–2023-09） | {ba:+.4f} | {ta:+.2f} |", f"| BTC 後半（2023-10 起） | {bb:+.4f} | {tb:+.2f} |", f"| ETH（跨市場） | {be:+.4f} | {te:+.2f} |", f"| 只報：BTC 2016–2020-08（BitMEX 先有，登記樣本以外） | {bp_:+.4f} | {tp_:+.2f} |", "",
           f"- 交易版（z ≥ 90% 做空、≤ 10% 做多，持 7 日，扣 0.12%）：{len(T)} 次，每次淨 {pc(T.mean())}（t {ts(T):+.2f}）；做空 {int((pos < 0).sum())} 次、做多 {int((pos > 0).sum())} 次；最近 3 年 {pc(l3.sum())}（{len(l3)}）；最近 12 個月 {pc(l12.sum())}（{len(l12)}）",
           f"- (1) 斜率 < 0、t ≤ −2.5：{'✓' if c1 else '✗'}；(2) 交易版：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) ETH：{'✓' if c4 else '✗'}",
           "- 按年交易版淨合計：" + "、".join(f"{y} {pc(g.sum())}（{len(g)}）" for y, g in T.groupby(T.index.year)), "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--fetch", action="store_true")
    if ap.parse_args().fetch:
        fetch_deribit("BTC-PERPETUAL"); fetch_deribit("ETH-PERPETUAL")
    else:
        main()
