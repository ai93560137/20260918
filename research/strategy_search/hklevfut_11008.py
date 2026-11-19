"""[IDEAS #11008] 假設 R9：港股槓桿／反向產品收市前再平衡——恒指期貨 1 分鐘，S＝09:30→15:30，L＝15:30→16:10。
規格同門檻以 IDEAS 預先登記為準（11-16 21:45 UTC），只測一次。
用法：HSIMAIN_DIR=<快取> python3 research/strategy_search/hklevfut_11008.py → HKLEVFUT_11008.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkclose_1727 as K   # noqa: E402  HSImain 載入
import hkctrl_1661 as HC   # noqa: E402  Newey-West

OUT = os.path.join(HERE, "HKLEVFUT_11008.md")
COST = 0.00015
SPLIT = "2022-11-01"
ts = K.ts


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    P = K.load()
    W = pd.DataFrame({"d": P.index.normalize(), "hm": P.index.strftime("%H:%M"), "c": P.values})
    W = W[W.hm.isin(["09:30", "15:30", "16:10"])].pivot_table(index="d", columns="hm", values="c", aggfunc="last").dropna()
    S = W["15:30"] / W["09:30"] - 1; L = W["16:10"] / W["15:30"] - 1
    ok_ = (S.abs() < 0.1) & (L.abs() < 0.03); S, L = S[ok_], L[ok_]
    X = (np.sign(S) * L)[S.abs() >= 0.01]
    Xb = (np.sign(S) * L)[S.abs() >= 0.02]; Xm = (np.sign(S) * L)[(S.abs() >= 0.01) & (S.abs() < 0.02)]
    Xx = np.column_stack([np.ones(len(S)), S.values]); b, t = HC.nw(Xx, L.values)
    a, bb = X[X.index < SPLIT], X[X.index >= SPLIT]
    net = X - COST; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    c1 = X.mean() > 0 and ts(X) >= 2.5 and b[1] > 0 and t[1] >= 2.5
    c2 = bb.mean() > 0 and bb.mean() >= 0.8 * a.mean()
    c3 = net.mean() > 0 and ts(net) >= 2.0 and l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3
    out = ["# #11008：假設 R9 槓桿／反向產品收市前再平衡——恒指期貨 15:30→16:10", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HK.HSImain 1 分鐘 K 日市；{len(S)} 日；單位：點子（基點）；只讀研究，只測一次；#1668 已睇過 CFD 每小時版本", "",
           "| 組 | 日數 | X 平均 | t | 為正 |", "|---|---|---|---|---|"]
    for lab, x in (("\\|S\\| ≥ 1%（主）", X), ("前半（–2022-10）", a), ("後半（2022-11 起）", bb), ("\\|S\\| ≥ 2%（劑量，只報）", Xb), ("1% ≤ \\|S\\| < 2%（只報）", Xm), ("扣 1.5 點子", net), ("扣成本：最近 3 年", l3), ("扣成本：最近 12 個月", l12)):
        out.append(f"| {lab} | {len(x)} | {bp(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% |")
    out += ["", f"- L 對 S 迴歸（全部日子，NW 5 期）：斜率 {b[1]:+.4f}（t {t[1]:+.2f}）",
            f"- 扣成本合計：最近 3 年 {bp(l3.sum())}、最近 12 個月 {bp(l12.sum())}",
            f"- (1) 主檢驗：{'✓' if c1 else '✗'}；(2) 冇減弱（後 ≥ 前 0.8）：{'✓' if c2 else '✗'}；(3) 賺錢：{'✓' if c3 else '✗'}",
            "- 按年 X 平均（\\|S\\| ≥ 1%）：" + "、".join(f"{y} {bp(g.mean())}（{len(g)}）" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
