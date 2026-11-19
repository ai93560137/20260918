"""[IDEAS #1691] 假設 H104：股指一個鐘大上落之後三個鐘反轉（2019 起）——未睇過嘅股指。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
用法：python3 research/strategy_search/jump2_1691.py → JUMP2_1691.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_1597 as SC  # noqa: E402

OUT = os.path.join(HERE, "JUMP2_1691.md")
MAIN = ["JPNIDXJPY", "AUSIDXAUD", "GBRIDXGBP"]; EXTRA = ["DEUIDXEUR", "EUSIDXEUR", "FRAIDXEUR"]; SEEN = ["USA500IDXUSD", "USATECHIDXUSD"]
COST = 0.0003


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 30 and x.std() > 0 else float("nan")


def ev(sym):
    s = SC.load(sym); s = s[s.index <= "2026-10-31 23:00"]; lon = s.index.tz_convert("Europe/London"); h = pd.Series(lon.hour, index=s.index); sd = s.rolling(500).std().shift(1); gap = pd.Series(s.index, index=s.index).diff().dt.total_seconds() / 3600
    ok = (gap.shift(-1) == 1) & (gap.shift(-2) == 1) & (gap.shift(-3) == 1) & (h < 17); sig = (s.abs() >= 3 * sd) & (s.abs() < 0.08); f3 = s.shift(-1) + s.shift(-2) + s.shift(-3)
    return (-np.sign(s) * f3)[sig & ok].dropna()


def main():
    bp = lambda x: f"{1e4 * x:+.2f}"  # noqa: E731
    out = ["# #1691：假設 H104 股指一個鐘大上落之後三個鐘反轉", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Dukascopy 每小時買入價；Y＝−sign(大上落)×之後三個鐘（正＝反轉）；單位：點子；只讀研究", "",
           "| 品種 | 組別 | 2019 前次數 | 2019 前 Y（t） | 2019 起次數 | 2019 起 Y（t） | 為正 | 最近 3 年（t） | 2019 起扣成本（t） |", "|---|---|---|---|---|---|---|---|---|"]
    Y = {}
    for grp, syms in (("未睇過", MAIN), ("歐洲（新下載）", EXTRA), ("已睇（美股）", SEEN)):
        for sym in syms:
            try:
                y = ev(sym)
            except Exception as exc:  # noqa: BLE001
                out.append(f"| {sym} | {grp} | 冇數據 {str(exc)[:30]} | | | | | | |"); continue
            if len(y) < 100:
                out.append(f"| {sym} | {grp} | 數據太少 | | | | | | |"); continue
            Y[sym] = y; a, b, b3 = y[y.index < "2019"], y[y.index >= "2019"], y[y.index >= "2023-11"]
            out.append(f"| {sym} | {grp} | {len(a)} | {bp(a.mean())}（{ts(a):+.2f}） | {len(b)} | {bp(b.mean())}（{ts(b):+.2f}） | {100 * (b > 0).mean():.0f}% | {bp(b3.mean())}（{ts(b3):+.2f}） | {bp(b.mean() - COST)}（{ts(b - COST):+.2f}） |")

    def pool(syms):
        z = pd.concat([Y[s] for s in syms if s in Y]); z = z[z.index >= "2019"]; d = z.groupby(z.index.normalize()).mean(); return z, d
    z, d = pool(MAIN); zb = pd.concat([Y[s] for s in MAIN if s in Y]); zb = zb[zb.index < "2019"]; d3 = d[d.index >= "2023-11"]; npos = sum(Y[s][Y[s].index >= "2019"].mean() > 0 for s in MAIN if s in Y)
    sup = d.mean() > 0 and ts(d) >= 3 and npos >= 2 and d3.mean() > 0; strg = z.mean() > zb.mean(); mon = sup and (d - COST).mean() > 0 and ts(d - COST) >= 2
    out += ["", f"- 三個未睇過股指合併（按日聚類，{len(d)} 日／{len(z)} 次）：2019 起 {bp(d.mean())}（t {ts(d):+.2f}）；最近 3 年 {bp(d3.mean())}（t {ts(d3):+.2f}）；2019 前 {bp(zb.mean())}；扣成本 {bp((d - COST).mean())}（t {ts(d - COST):+.2f}）"]
    if any(s in Y for s in EXTRA):
        z2, d2 = pool(EXTRA); out.append(f"- 歐洲股指合併：2019 起 {bp(d2.mean())}（t {ts(d2):+.2f}，{len(d2)} 日）")
    out += [f"- 為正 {npos}／{len([s for s in MAIN if s in Y])}；支持 {'✓' if sup else '✗'}；加強 {'✓' if strg else '✗'}；賺錢 {'✓' if mon else '✗'}", f"- 判決：**{'✅ 有發現（只出影子提案）' if mon else ('❌ 證偽' if d.mean() <= 0 else '❌ 未過')}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
