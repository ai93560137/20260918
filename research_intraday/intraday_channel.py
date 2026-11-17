#!/usr/bin/env python3
"""蛇蟠陣日內變體：通道 = 前 K 根「完整」TF K 線的最高／最低；底層 K 線觸價 stop 成交（開盤跳過軌價則按開盤）。
雙向 sar（觸反向軌反手）／只做多（觸下軌只平倉）。同一底層 K 線雙向都觸：取距開盤較近一側。
成本 cost：每筆來回扣一次（點）。不設「每日每方向一次」（日內時框無意義），但同一底層 K 只成交一次。
"""
import numpy as np, pandas as pd

def load(path, kind):
    if kind == "duka":   # time_utc,open,high,low,close,volume
        df = pd.read_csv(path, parse_dates=["time_utc"]).rename(columns={"time_utc": "t"})
    else:                # MT5: Time,Open,...（券商 UTC+3，只用嚟切 K，唔影響損益）
        df = pd.read_csv(path, low_memory=False).rename(columns=str.lower)
        df = df[df["time"] != "Time"]
        for c in ("open", "high", "low", "close"): df[c] = df[c].astype(float)
        df["t"] = pd.to_datetime(df["time"], format="%Y.%m.%d %H:%M:%S")
    return df[["t", "open", "high", "low", "close"]].sort_values("t").drop_duplicates("t").reset_index(drop=True)

def channel(df, tf, k, day_shift_h=None):
    """回傳每根底層 K 對應嘅 (上軌, 下軌)：只用該底層 K 所屬 TF 桶之前已完成嘅 K 根 TF。"""
    t = df["t"]
    if tf == "D":
        bucket = (t + pd.Timedelta(hours=day_shift_h)).dt.floor("D")
    else:
        bucket = t.dt.floor(tf)
    g = df.groupby(bucket).agg(h=("high", "max"), l=("low", "min"))
    up = g["h"].rolling(k).max().shift(1)
    dn = g["l"].rolling(k).min().shift(1)
    return bucket.map(up).to_numpy(), bucket.map(dn).to_numpy()

def run(df, up, dn, cost, long_only=False):
    o, h, l = df["open"].to_numpy(), df["high"].to_numpy(), df["low"].to_numpy()
    years = df["t"].dt.year.to_numpy()
    pos, entry = 0, 0.0
    trades = []   # (pnl, side, exit_year)
    held = 0
    for i in range(len(o)):
        U, Dn = up[i], dn[i]
        if pos != 0: held += 1
        if U != U or Dn != Dn:   # NaN
            continue
        hitU = h[i] >= U and pos <= 0
        hitD = l[i] <= Dn and pos >= 0 and not (long_only and pos == 0)
        if hitU and hitD:
            if abs(o[i] - U) <= abs(o[i] - Dn): hitD = False
            else: hitU = False
        if hitU:
            px = max(o[i], U)
            if pos < 0: trades.append(((entry - px) - cost, -1, years[i]))
            pos, entry = 1, px
        elif hitD:
            px = min(o[i], Dn)
            if pos > 0: trades.append(((px - entry) - cost, 1, years[i]))
            pos, entry = (0 if long_only else -1), px
    return trades, held / len(o)

def stats(tr):
    if len(tr) < 5: return dict(n=len(tr), tot=0, t=0, pf=0)
    g = np.array([x[0] for x in tr]); w = g[g > 0].sum(); ls = -g[g < 0].sum()
    return dict(n=len(g), tot=g.sum(), t=g.mean() / (g.std(ddof=1) / np.sqrt(len(g))), pf=w / ls if ls else 99)
