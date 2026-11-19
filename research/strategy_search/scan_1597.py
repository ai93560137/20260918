"""[IDEAS #1597] 假設 H29：全日時段規律，機械式「前半搵、後半驗」，避開倫敦 20–24 點。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/scan_1597.py → SCAN_1597.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixusd_1571 as FX  # noqa: E402

OUT = os.path.join(HERE, "SCAN_1597.md")
A = {"EURUSD": (0.00008, "2016-01-01"), "USDJPY": (0.00008, "2016-01-01"), "GBPUSD": (0.00008, "2016-01-01"), "AUDUSD": (0.00008, "2016-01-01"), "USDCAD": (0.00010, "2016-01-01"), "USDCHF": (0.00010, "2016-01-01"),
     "NZDUSD": (0.00010, "2016-01-01"), "EURGBP": (0.00012, "2016-01-01"), "EURJPY": (0.00012, "2016-01-01"), "XAUUSD": (0.00025, "2016-01-01"),
     "USA500IDXUSD": (0.00012, "2019-01-01"), "USATECHIDXUSD": (0.00012, "2019-01-01"), "LIGHTCMDUSD": (0.00040, "2019-01-01"), "COPPERCMDUSD": (0.00040, "2019-01-01")}
SEEN = {("EURUSD", h) for h in (10, 11, 12)} | {("EURGBP", h) for h in (10, 11, 12)} | {("EURJPY", h) for h in (10, 11, 12)}


def load(sym):
    if sym == "XAUUSD":
        import pickle
        fn = "/tmp/h1_XAUUSD.pkl"
        if os.path.exists(fn):
            return pickle.load(open(fn, "rb"))[0]
        sys.path.insert(0, os.path.join(HERE, "..", "gb_rulesim")); import gb_rulesim as gb; import math
        from concurrent.futures import ThreadPoolExecutor
        g = gb.Gcs(); names = sorted(g.list("xau/sig/duka_h1/"))
        with ThreadPoolExecutor(8) as ex:
            parts = list(ex.map(lambda nm: g.read_json(nm) or [], names))
        rows = {int(r[0]): math.log(r[4] / r[1]) for p in parts for r in p if r[2] != r[3] and r[1] > 0 and r[4] > 0}
        s = pd.Series(rows).sort_index(); s.index = pd.to_datetime(s.index, unit="s", utc=True); s = s[s.abs() < 0.1]; pickle.dump((s, len(names)), open(fn, "wb")); print("XAUUSD", len(names), len(s)); return s
    return FX.load(sym)[0]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 100 and x.std() > 0 else 0.0


def sh(x):
    return float(x.mean() / x.std() * np.sqrt(252)) if len(x) > 50 and x.std() > 0 else float("nan")


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    cand, ncell = [], 0
    for sym, (cost, split) in A.items():
        s = load(sym); loc = s.index.tz_convert("Europe/London"); df = pd.DataFrame({"r": s.values, "h": loc.hour, "d": loc.normalize().tz_localize(None)}); df = df[(df.d.dt.dayofweek < 5) & (df.d <= "2026-10-31")]
        piv = df.pivot_table(index="d", columns="h", values="r", aggfunc="sum"); best = []
        for h in range(19):
            if h not in piv or h + 1 not in piv:
                continue
            w = (piv[h] + piv[h + 1]).dropna(); ncell += 1; d = w[w.index < split]; t = ts(d)
            if abs(t) >= 4:
                best.append((abs(t), h, w))
        best.sort(key=lambda z: -z[0]); kept = []
        for at, h, w in best:
            if all(abs(h - k) > 1 for k in kept):
                kept.append(h); cand.append((sym, h, w, cost, split))
    out = ["# #1597：假設 H29 全日時段規律——機械式「前半搵、後半驗」", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；倫敦時間兩個鐘視窗，避開 20–24 點；共 {ncell} 格；入選門檻 發現期 |t| ≥ 4；單位：點子（0.01%），方向＝發現期方向", "",
           "| 資產 | 倫敦視窗 | 方向 | 發現期（t） | 驗證期（t） | 驗證期扣成本 Sharpe | 最近 5 年扣成本 | 通過 | 賺錢 | 備註 |", "|---|---|---|---|---|---|---|---|---|---|"]
    npass = nmoney = 0
    for sym, h, w, cost, split in cand:
        d, v = w[w.index < split], w[w.index >= split]; sg = np.sign(d.mean()); d, v = sg * d, sg * v; n = v - cost; n5 = n[n.index >= "2021-11-01"]
        ps = v.mean() > 0 and ts(v) >= 2.5 and v.mean() >= d.mean() / 2; mn = ps and sh(n) > 0.5 and n5.mean() > 0; seen = (sym, h) in SEEN; npass += ps and not seen; nmoney += mn and not seen
        out.append(f"| {sym} | {h}–{h + 2} 點 | {'做多' if sg > 0 else '做空'} | {bp(d.mean())}（{ts(d):+.1f}） | {bp(v.mean())}（{ts(v):+.1f}） | {sh(n):.2f} | {bp(n5.mean())} | {'✅' if ps else '❌'} | {'✅' if mn else '❌'} | {'已睇過（對照）' if seen else ''} |")
    out += ["", f"- 入選 {len(cand)} 格；未睇過而通過驗證 {npass} 格；未睇過而賺錢 {nmoney} 格", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
