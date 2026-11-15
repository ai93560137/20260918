"""[IDEAS #1688／#1689] 假設 H101：歐洲股指、德債、布蘭特、白銀時段掃描；H102：原有 14 個品種嘅兩個鐘視窗。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/scan4_1688.py [h101|h102] → SCAN4_1688.md／SCAN2H_1689.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

NEW = {"DEUIDXEUR": (0.00012, "2019-01-01"), "EUSIDXEUR": (0.00012, "2019-01-01"), "FRAIDXEUR": (0.00012, "2019-01-01"), "BRENTCMDUSD": (0.00040, "2019-01-01"), "BUNDTREUR": (0.00010, "2019-01-01"), "XAGUSD": (0.00040, "2019-01-01")}
SEEN2 = {("EURUSD", 11), ("EURGBP", 11), ("EURJPY", 11), ("EURUSD", 10), ("EURGBP", 10), ("EURJPY", 10), ("EURUSD", 12), ("EURGBP", 12), ("EURJPY", 12)}


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 100 and x.std() > 0 else 0.0


def scan(assets, widths):
    rows, ncell, note = [], 0, []
    for sym, (cost, split) in assets.items():
        try:
            s = SC.load(sym)
        except Exception as exc:  # noqa: BLE001
            note.append(f"{sym} 冇數據（{str(exc)[:40]}）"); continue
        s = s[s.index <= "2026-10-31 23:00"]; lon = s.index.tz_convert("Europe/London"); df = pd.DataFrame({"r": s.values, "h": lon.hour, "d": lon.normalize().tz_localize(None)}); df = df[(df.d.dt.dayofweek < 5) & (df.r.abs() < 0.05)]
        if len(df) < 20000:
            note.append(f"{sym} 數據太少（{len(df)} 根）"); continue
        P = df.pivot_table(index="d", columns="h", values="r", aggfunc="first"); sp = pd.Timestamp(split)
        for w in widths:
            for h in range(0, 20 - w + 1):
                if any(k not in P for k in range(h, h + w)):
                    continue
                x = P[list(range(h, h + w))].dropna().sum(axis=1); ncell += 1; a, b, b3 = x[x.index < sp], x[x.index >= sp], x[x.index >= "2023-11-01"]; ta = ts(a)
                if abs(ta) < 3.5:
                    continue
                sg = np.sign(a.mean()); n = sg * b - cost; val = ts(sg * b) >= 2.5 and sg * b.mean() >= 0.75 * abs(a.mean()) and sg * b3.mean() > 0; mon = val and n.mean() > 0 and ts(n) >= 2
                rows.append((sym, h, w, sg, a.mean(), ta, b.mean(), ts(b), b3.mean(), n.mean(), ts(n), val, mon, float(n.mean() / n.std() * np.sqrt(252)) if n.std() > 0 else 0.0))
    return rows, ncell, note


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    mode = sys.argv[1] if len(sys.argv) > 1 else "h101"
    if mode == "h101":
        rows, ncell, note = scan(NEW, (1, 2)); title, out_fn = "#1688：假設 H101 歐洲股指、德債、布蘭特、白銀時段掃描", "SCAN4_1688.md"
    else:
        rows, ncell, note = scan(SC.A, (2,)); title, out_fn = "#1689：假設 H102 原有 14 個品種嘅兩個鐘視窗掃描", "SCAN2H_1689.md"
    out = [f"# {title}", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；倫敦時間 0–19 點；共 {ncell} 格；發現 |t| ≥ 3.5；驗證 t ≥ 2.5＋後半 ≥ 前半 75%＋最近 3 年同號；單位：點子；只讀研究" + ("；" + "；".join(note) if note else ""), "",
           "| 品種 | 倫敦時間 | 方向 | 前半每日（t） | 後半每日（t） | 最近 3 年 | 後半扣成本（t） | 後半淨 Sharpe | 驗證 | 賺錢 | 備註 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: -abs(r[5])):
        seen = "已知（歐元中午前）" if (r[0], r[1]) in SEEN2 or (r[0], r[1] + r[2] - 1) in SEEN2 else ""
        out.append(f"| {r[0]} | {r[1]}–{r[1] + r[2]} 點 | {'多' if r[3] > 0 else '空'} | {bp(r[4])}（{r[5]:+.2f}） | {bp(r[6])}（{r[7]:+.2f}） | {bp(r[8])} | {bp(r[9])}（{r[10]:+.2f}） | {r[13]:.2f} | {'✅' if r[11] else '❌'} | {'✅' if r[12] else '❌'} | {seen} |")
    new = [r for r in rows if r[12] and not ((r[0], r[1]) in SEEN2 or (r[0], r[1] + r[2] - 1) in SEEN2)]
    out += ["", f"- 發現 {len(rows)} 格；驗證通過 {sum(r[11] for r in rows)} 格；賺錢 {sum(r[12] for r in rows)} 格；其中唔係已知嘅 {len(new)} 格", f"- 判決：**{'✅ 有新發現（要再查買入價失真同文獻）' if new else '❌ 冇新發現'}**", ""]
    open(os.path.join(HERE, out_fn), "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
