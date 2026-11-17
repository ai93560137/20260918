"""[IDEAS #11082] 假設 R83：Upbit 比特幣韓元成交額一週異常放大 → 之後一週 BTC 偏弱。規格同門檻以 IDEAS 預先登記為準（11-17 15:43 UTC），只測一次。
數據：Upbit 公開 candles（每次 200 根、停 0.5 秒；只放本機 LOCAL_DATA_DIR/upbit_vol.csv，唔入 repo）；Yahoo 日線。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/upbitvol_11082.py [--fetch] → UPBITVOL_11082.md"""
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
import hashrib_11071 as HR  # noqa: E402  px()
import hkctrl_1661 as HC    # noqa: E402

OUT = os.path.join(HERE, "UPBITVOL_11082.md")
LOCAL = os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data")
CSV = os.path.join(LOCAL, "upbit_vol.csv")
COST, SPLIT, END = 0.0012, "2022-01-01", "2026-10-26"


def fetch():
    out = {}
    for mk in ("KRW-BTC", "KRW-ETH"):
        to = pd.Timestamp.now(tz="UTC")
        while True:
            url = f"https://api.upbit.com/v1/candles/days?market={mk}&count=200&to={to:%Y-%m-%dT%H:%M:%SZ}"
            d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-data-fetch"}), timeout=60).read()); time.sleep(0.5)
            if not d:
                break
            for x in d:
                out.setdefault(x["candle_date_time_utc"][:10], {})[mk] = x["candle_acc_trade_price"]
            to = pd.Timestamp(d[-1]["candle_date_time_utc"], tz="UTC")
            if len(d) < 200:
                break
    df = pd.DataFrame.from_dict(out, orient="index").sort_index(); df.index.name = "date_utc"; df.to_csv(CSV); print(len(df), df.index[0], df.index[-1])


def weekly(col, tk):
    v = pd.read_csv(CSV, parse_dates=["date_utc"]).set_index("date_utc")[col].astype(float); p = HR.px(tk); rows, hist = [], []
    for m in pd.date_range("2017-10-02", END, freq="W-MON"):
        w = v[(v.index >= m - pd.Timedelta(days=7)) & (v.index < m)]
        if len(w) < 7 or w.isna().any() or w.sum() <= 0:
            continue
        s = float(w.sum()); prev = [h for d_, h in hist if d_ >= m - pd.Timedelta(weeks=52)]; hist.append((m, s))
        if len(prev) < 50:
            continue
        p0, p1 = p.asof(m), p.asof(m + pd.Timedelta(days=7))
        if np.isfinite(p0) and np.isfinite(p1):
            rows.append((m, np.log(s) - np.log(np.median(prev)), p1 / p0 - 1))
    W = pd.DataFrame(rows, columns=["d", "V", "r"]).set_index("d")
    W["hi"] = [float((W.V.iloc[max(0, i - 52):i] < W.V.iloc[i]).mean() >= 0.8) if i >= 52 else np.nan for i in range(len(W))]
    return W


def sl(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.V.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    B = weekly("KRW-BTC", "BTC-USD"); E = weekly("KRW-ETH", "ETH-USD")
    b, t = sl(B); ba, ta = sl(B[B.index < SPLIT]); bb, tb = sl(B[B.index >= SPLIT]); be, te = sl(E)
    T = B.dropna(subset=["hi"]); pos = 1 - T.hi; X = pos * T.r - COST * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), T.r.values]), X.values, lag=4)
    l3 = X.index >= "2023-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), T.r[l3].values]), X[l3].values, lag=4)
    c1 = b < 0 and t <= -2.5; c2 = al[0] > 0; c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = a3[0] > 0; c5 = be < 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11082：假設 R83 Upbit 成交狂熱 → 之後一週 BTC", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Upbit 每日韓元成交額（本機，唔入 repo）；V＝ln(7 日合計) − ln(之前 52 週中位數)；{len(B)} 週（{B.index[0]:%Y-%m}–{B.index[-1]:%Y-%m}）；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（V 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **BTC 全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2021） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2022 起） | {pc(bb)} | {tb:+.2f} |", f"| ETH | {pc(be)} | {te:+.2f} |", "",
           f"- BTC 下一週：V 高之後 {pc(T.r[T.hi == 1].mean())}（{int(T.hi.sum())} 週）、其餘 {pc(T.r[T.hi == 0].mean())}",
           f"- 交易關（V 高就空倉）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0])}（t {t3[0]:+.2f}）",
           f"- (1) 斜率 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) ETH：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--fetch", action="store_true")
    fetch() if ap.parse_args().fetch else main()
