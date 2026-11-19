"""[IDEAS #11065] 假設 R66：韓國泡菜溢價高 → 之後一週比特幣偏弱。規格同門檻以 IDEAS 預先登記為準（11-17 12:57 UTC），只測一次。
數據：Upbit 公開 candles（每次 200 根、停 0.5 秒）→ 本機 UPBIT_CSV（唔入 repo）；Yahoo BTC-USD／ETH-USD；FRED DEXKOUS。
用法：python3 research/strategy_search/kimchi_11065.py [--fetch] → KIMCHI_11065.md"""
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

OUT = os.path.join(HERE, "KIMCHI_11065.md")
MD = os.path.join(HERE, "..", "macro_data")
CSV = os.environ.get("UPBIT_CSV", "/tmp/upbit_krw_daily.csv")   # 11-17：條款未核實，只放本機、唔入 repo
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
                out.setdefault(x["candle_date_time_utc"][:10], {})[mk] = x["trade_price"]
            to = pd.Timestamp(d[-1]["candle_date_time_utc"], tz="UTC")
            if len(d) < 200:
                break
        print(mk, "done")
    df = pd.DataFrame.from_dict(out, orient="index").sort_index(); df.index.name = "date_utc"; df.to_csv(CSV); print(len(df), df.index[0], df.index[-1])


def yclose(tk):
    t, c = DR.load(tk); px = pd.Series(np.asarray(c, float), index=pd.to_datetime(np.asarray(t, "int64"), unit="s").normalize()); return px[~px.index.duplicated()].sort_index()


def weekly(col, tk):
    u = pd.read_csv(CSV, parse_dates=["date_utc"]).set_index("date_utc")[col].astype(float)
    fx = pd.read_csv(os.path.join(MD, "fred_DEXKOUS.csv"), na_values=".").set_index("observation_date").iloc[:, 0].dropna(); fx.index = pd.to_datetime(fx.index)
    px = yclose(tk); fxl = fx.shift(1).reindex(u.index, method="ffill")   # 前一個 FRED 匯率
    # Upbit 日線 candle_date_time_utc＝當日 00:00 開、翌日 00:00 收；Yahoo 加密日線時間戳＝當日 00:00 UTC、收市＝翌日 00:00 → 同一個日期對齊
    K = (u / (px.reindex(u.index) * fxl) - 1).dropna(); K = K[K.abs() < 0.5]; rows = []
    for m in pd.date_range("2017-10-02", END, freq="W-MON"):
        k7 = K[(K.index >= m - pd.Timedelta(days=7)) & (K.index < m)]; hist = K[(K.index >= m - pd.Timedelta(weeks=52)) & (K.index < m - pd.Timedelta(days=7))]
        if len(k7) < 5 or len(hist) < 300:
            continue
        z = (k7.mean() - hist.mean()) / hist.std(); p0, p1 = px.asof(m), px.asof(m + pd.Timedelta(days=7))
        if np.isnan(p0) or np.isnan(p1):
            continue
        rows.append((m, float(z), float(k7.mean()), p1 / p0 - 1))
    return pd.DataFrame(rows, columns=["d", "z", "k", "r"]).set_index("d")


def slope(W):
    b, t = HC.nw(np.column_stack([np.ones(len(W)), W.z.values]), W.r.values, lag=4); return float(b[1]), float(t[1])


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    B = weekly("KRW-BTC", "BTC-USD"); E = weekly("KRW-ETH", "ETH-USD")
    b, t = slope(B); A_, B_ = B[B.index < SPLIT], B[B.index >= SPLIT]; ba, ta = slope(A_); bb, tb = slope(B_); be, te = slope(E)
    pos = (B.z < 1).astype(float); X = pos * B.r - COST * pos.diff().abs().fillna(0); al, tal = HC.nw(np.column_stack([np.ones(len(X)), B.r.values]), X.values, lag=4)
    l3 = X.index >= "2023-11-01"; a3, t3 = HC.nw(np.column_stack([np.ones(int(l3.sum())), B.r[l3].values]), X[l3].values, lag=4)
    c1 = b < 0 and t <= -2.5; c2 = al[0] > 0; c3 = ba < 0 and bb < 0 and abs(bb) >= 0.8 * abs(ba); c4 = a3[0] > 0; c5 = be < 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11065：假設 R66 韓國泡菜溢價高 → 之後一週比特幣", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Upbit KRW-BTC÷（Yahoo BTC-USD × FRED 韓元）− 1；{len(B)} 週（{B.index[0]:%Y-%m}–{B.index[-1]:%Y-%m}）；溢價週平均中位數 {pc(B.k.median())}；只讀研究，只測一次", "",
           "| 檢驗 | 斜率（z 每 1 單位，下週回報） | NW t |", "|---|---|---|",
           f"| **BTC 全期** | {pc(b)} | {t:+.2f} |", f"| 前半（–2021） | {pc(ba)} | {ta:+.2f} |", f"| 後半（2022 起） | {pc(bb)} | {tb:+.2f} |", f"| ETH（跨市場） | {pc(be)} | {te:+.2f} |", "",
           f"- BTC 下一週：z ≥ 1 之後 {pc(B.r[B.z >= 1].mean())}（{int((B.z >= 1).sum())} 週）、其餘 {pc(B.r[B.z < 1].mean())}",
           f"- 交易關（z ≥ 1 空倉）：alpha 每週 {pc(al[0])}（t {tal[0]:+.2f}）；最近 3 年 alpha {pc(a3[0])}（t {t3[0]:+.2f}）",
           f"- (1) 斜率 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) alpha > 0：{'✓' if c2 else '✗'}；(3) 冇減弱：{'✓' if c3 else '✗'}；(4) 近 3 年：{'✓' if c4 else '✗'}；(5) ETH：{'✓' if c5 else '✗'}", "",
           f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--fetch", action="store_true")
    fetch() if ap.parse_args().fetch else main()
