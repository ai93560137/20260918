"""[IDEAS #11018] 假設 R19：內地休市日做多恒指期貨日內（10:00 買、16:00 賣）。規格同門檻以 IDEAS 預先登記為準（11-17 00:00 UTC），只測一次。
用法：HSIMAIN_DIR=<快取> python3 research/strategy_search/hkholfut_11018.py → HKHOLFUT_11018.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkclose_1727 as K    # noqa: E402  HSImain
import hkreopen_1658 as HR  # noqa: E402  上證日線

OUT = os.path.join(HERE, "HKHOLFUT_11018.md")
COST = 0.00015
SPLIT = "2022-11-01"


def welch(a, b):
    return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    P = K.load()
    W = pd.DataFrame({"d": P.index.normalize(), "hm": P.index.strftime("%H:%M"), "c": P.values})
    W = W[W.hm.isin(["09:30", "10:00", "16:00", "16:30"])].pivot_table(index="d", columns="hm", values="c", aggfunc="last")
    W = W[W.index.dayofweek < 5]
    sh = HR.yahoo_ohlcv("000001.SS")
    W = W[W.index <= sh.index.max()]   # 11-17 修正：上證快取只到 2026-10-26，之後日子會被誤當休市日
    hol = ~W.index.isin(sh.index)
    r = (W["16:00"] / W["10:00"] - 1).where(lambda x: x.abs() < 0.1)
    H, N = r[hol].dropna(), r[~hol].dropna(); net = H - COST
    a, b = net[net.index < SPLIT], net[net.index >= SPLIT]; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    tw = welch(H, N)
    c1 = net.mean() > 0 and K.ts(net) >= 2.5; c2 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean()
    c3 = l3.sum() > 0 and l12.sum() > 0; c4 = tw >= 2.0
    ok = c1 and c2 and c3 and c4
    r2 = (W["16:00"] / W["09:30"] - 1)[hol].dropna(); r3 = (W["16:30"] / W["10:00"] - 1)[hol].dropna()
    blk = (pd.Series(hol, index=W.index) != pd.Series(hol, index=W.index).shift()).cumsum(); seg = net.groupby(blk[net.index]).sum()
    out = ["# #11018：假設 R19 內地休市日做多恒指期貨日內（10:00→16:00）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HK.HSImain 1 分鐘 K 日市 2018-11–2026-10；休市日＝香港有期貨而上證冇開市嘅平日；扣 1.5 點子；樣本截到上證快取最後一日（第一次跑將 2026-10-27–30 誤當休市日，已修正）；只讀研究；同一批日子 #1728 已睇過盈富路徑（工具核對，唔係樣本外）", "",
           "| 組 | 日數 | 每日淨平均 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("休市日（主）", net), ("前半（–2022-10）", a), ("後半（2022-11 起）", b), ("最近 3 年", l3), ("最近 12 個月", l12)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {K.ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {pc(x.sum())} |")
    out += ["", f"- 普通日同窗（未扣成本）{pc(N.mean())}（{len(N)} 日）；休市日未扣成本 {pc(H.mean())}；Welch {tw:+.2f}",
            f"- 只報：09:30→16:00 {pc(r2.mean())}（t {K.ts(r2):+.2f}）；10:00→16:30 {pc(r3.mean())}（t {K.ts(r3):+.2f}）；每段合計（淨）{len(seg)} 段平均 {pc(seg.mean())}（t {K.ts(seg):+.2f}）",
            f"- (1) 淨 > 0、t ≥ 2.5：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 對照 Welch ≥ 2：{'✓' if c4 else '✗'}",
            "- 按年淨合計：" + "、".join(f"{y} {pc(g.sum())}（{len(g)}）" for y, g in net.groupby(net.index.year)), "",
            f"## 判決：**{'✅ 合格（工具核對；唔係樣本外）' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
