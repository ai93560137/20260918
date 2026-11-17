"""[IDEAS #11088] 人手大恒指開倉係咪反向指標。規格同判準以 IDEAS 預先登記為準（11-17 18:58 UTC），只計一次。
數據（只讀，原始檔只放本機 LOCAL_DATA_DIR/futu/）：pnl.json（富途 deals）、k1m/hsi2026.csv（HSImain 1 分鐘，GCS futu/research/k1m）。
repo 只寫筆數、點數統計、t；唔寫金額、價錢、戶口。
用法：LOCAL_DATA_DIR=<本機> python3 research/strategy_search/manualflow_11088.py → MANUALFLOW_11088.md"""
import datetime as dt
import json
import os
import re

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "MANUALFLOW_11088.md")
BASE = os.path.join(os.environ.get("LOCAL_DATA_DIR", "/tmp/local_data"), "futu")


def events(doc):
    ds = sorted((dt.datetime.strptime(str(d["time"])[:19], "%Y-%m-%d %H:%M:%S"), str(d["code"]), 1 if str(d["side"]).upper() in ("BUY", "BUY_BACK") else -1, abs(float(d["qty"])))
                for d in doc["deals"] if re.match(r"^HK\.HSI\d{4}$", str(d["code"])))
    pos, ev = {}, []
    for t, code, s, q in ds:
        p0 = pos.get(code, 0.0); p1 = p0 + s * q; pos[code] = p1
        if abs(p1) > abs(p0) + 1e-9 and np.sign(p1) == s:     # 開新倉或同方向加倉（包括反手後新倉部分）
            if ev and ev[-1][1] == s and (t - ev[-1][2]) <= dt.timedelta(minutes=30):
                ev[-1][2] = t; continue
            ev.append([t, s, t])
    return [(e[0], e[1]) for e in ev]


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 else float("nan")


def main():
    doc = json.load(open(os.path.join(BASE, "pnl.json")))
    k = pd.read_csv(os.path.join(BASE, "k1m", "hsi2026.csv"), usecols=["time_hkt", "close"]); k.index = pd.to_datetime(k.time_hkt); c = k.close.sort_index()
    rows = []
    for t, s in events(doc):
        t0 = pd.Timestamp(t).floor("min")
        if t0 not in c.index:
            continue
        r = {"t": t0, "s": s}
        for h in (60, 1440):
            t1 = t0 + pd.Timedelta(minutes=h); j = c.index.searchsorted(t1)
            r[h] = (c.iloc[j] - c.loc[t0]) * s if j < len(c) and (c.index[j] - t1) <= pd.Timedelta(hours=18) else np.nan
        rows.append(r)
    E = pd.DataFrame(rows).set_index("t").sort_index(); a = E[60].dropna(); half = len(a) // 2; A, B = a.iloc[:half], a.iloc[half:]
    contra = a.mean() < 0 and ts(a) <= -2.5 and A.mean() < 0 and B.mean() < 0; skill = a.mean() > 0 and ts(a) >= 2.5
    verdict = "反向指標有用" if contra else ("使用者入市時機有料" if skill else "冇訊號")
    pc = lambda v: f"{v:+.1f} 點"  # noqa: E731
    out = ["# #11088：人手大恒指開倉係咪反向指標", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；使用者人手 HSI 期貨開／加倉事件（30 分鐘內同方向合併）；恒指主連 1 分鐘；正＝市場順使用者方向；只寫點數統計", "",
           "| 組 | 事件數 | 平均 | 中位 | 順佢方向比例 | t |", "|---|---|---|---|---|---|"]
    for lab, x in (("**60 分鐘全部**", a), (f"60 分鐘前半（至 {A.index[-1]:%m-%d}）", A), ("60 分鐘後半", B),
                   ("60 分鐘：做好", E[60][E.s > 0].dropna()), ("60 分鐘：做淡", E[60][E.s < 0].dropna()), ("1 日（參考）", E[1440].dropna())):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {pc(x.median())} | {100 * (x > 0).mean():.0f}% | {ts(x):+.2f} |")
    out += ["", f"- 事件期間 {E.index[0]:%Y-%m-%d} 至 {E.index[-1]:%Y-%m-%d}；同期恒指主連 60 分鐘絕對變化中位約 {c.diff(60).abs().median():.0f} 點（比例參考）", "",
            f"## 判決：**{verdict}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
