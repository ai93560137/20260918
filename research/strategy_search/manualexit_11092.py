"""[IDEAS #11092] 人手 HSI 贏單／蝕單平倉之後恒指走勢（走早咗？）。規格同判準以 IDEAS 預先登記為準（11-17 21:45 UTC），只計一次。
數據（只讀，原始檔只放本機 LOCAL_DATA_DIR/futu/）：pnl.json、k1m/hsi2026.csv。repo 只寫點數統計。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/manualexit_11092.py → MANUALEXIT_11092.md"""
import datetime as dt
import json
import os
import re

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "MANUALEXIT_11092.md")
BASE = os.path.join(os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data"), "futu")


def exits(doc):
    ds = sorted((dt.datetime.strptime(str(d["time"])[:19], "%Y-%m-%d %H:%M:%S"), str(d["code"]), 1 if str(d["side"]).upper() in ("BUY", "BUY_BACK") else -1, abs(float(d["qty"])), float(d["price"]))
                for d in doc["deals"] if re.match(r"^HK\.HSI\d{4}$", str(d["code"])))
    book, ev = {}, {}
    for t, code, s, q, px in ds:
        b = book.setdefault(code, []); pnl = 0.0; closed = 0.0; side = None
        while q > 1e-9 and b and b[0][0] == -s:
            lot = b[0]; k = min(q, lot[1]); pnl += (px - lot[2]) * lot[0] * k; closed += k; side = lot[0]
            lot[1] -= k; q -= k
            if lot[1] <= 1e-9:
                b.pop(0)
        if closed:
            key = (t.replace(second=0, microsecond=0), side); e = ev.setdefault(key, [0.0, 0.0]); e[0] += pnl; e[1] += closed
        if q > 1e-9:
            b.append([s, q, px])
    return [(k[0], k[1], v[0]) for k, v in sorted(ev.items())]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 else float("nan")


def main():
    k = pd.read_csv(os.path.join(BASE, "k1m", "hsi2026.csv"), usecols=["time_hkt", "close"]); k.index = pd.to_datetime(k.time_hkt); c = k.close.sort_index()
    rows = []
    for t, side, pnl in exits(json.load(open(os.path.join(BASE, "pnl.json")))):
        t0 = pd.Timestamp(t)
        if t0 not in c.index:
            continue
        r = {"t": t0, "win": pnl > 0}
        for h in (60, 240):
            t1 = t0 + pd.Timedelta(minutes=h); j = c.index.searchsorted(t1)
            r[h] = (c.iloc[j] - c.loc[t0]) * side if j < len(c) and (c.index[j] - t1) <= pd.Timedelta(hours=18) else np.nan
        rows.append(r)
    E = pd.DataFrame(rows).set_index("t")
    out = ["# #11092：人手 HSI 平倉之後恒指走勢（贏單係咪走早咗）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；平倉事件（同分鐘同方向合併）{len(E)} 個，{E.index[0]:%Y-%m-%d} 至 {E.index[-1]:%Y-%m-%d}；正＝市場繼續順原倉方向；只寫點數統計", "",
           "| 組 | 事件數 | 平均 | 中位 | 繼續順勢比例 | t |", "|---|---|---|---|---|---|"]
    for lab, m in (("贏單平倉", E.win), ("蝕單平倉", ~E.win)):
        for h in (60, 240):
            x = E.loc[m, h].dropna()
            out.append(f"| {lab}，之後 {h} 分鐘 | {len(x)} | {x.mean():+.1f} 點 | {x.median():+.1f} 點 | {100 * (x > 0).mean():.0f}% | {ts(x):+.2f} |")
    w = E.loc[E.win, 240].dropna(); ok = w.mean() > 0 and ts(w) >= 2.5
    out += ["", f"## 判決：**{'✓ 支持（贏單走早咗）' if ok else '✗ 唔支持'}**（贏單平倉後 240 分鐘平均 {w.mean():+.1f} 點，t {ts(w):+.2f}）", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
