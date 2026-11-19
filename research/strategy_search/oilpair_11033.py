"""[IDEAS #11033] 假設 R34：布蘭特同 WTI 油價差偏離之後回歸（BNO、USO 一長一短）。規格同門檻以 IDEAS 預先登記為準（11-17 11:53 UTC），只測一次。
用法：python3 research/strategy_search/oilpair_11033.py → OILPAIR_11033.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdiv_1651 as H  # noqa: E402  Yahoo 日線

OUT = os.path.join(HERE, "OILPAIR_11033.md")
START, END, COST, SPLIT = "2011-01-01", "2026-10-31", 0.0020, "2019-01-01"


def data():
    b, _ = H.fetch("BNO"); u, _ = H.fetch("USO"); d = pd.concat([b.rename("b"), u.rename("u")], axis=1).dropna(); d = d[d.index <= END]
    d["r"] = np.log(d.b / d.u); d["z"] = (d.r - d.r.rolling(60).mean().shift(1)) / d.r.rolling(60).std().shift(1); return d


def trades(d, thr):
    """訊號日收市見 z，翌日收市入；z 過 0 或者滿 20 日，翌日收市出。回傳 [(入場日, 淨回報)]。"""
    out, i, n = [], 60, len(d); z, b, u, idx = d.z.values, d.b.values, d.u.values, d.index
    while i < n - 2:
        if idx[i] < pd.Timestamp(START) or not np.isfinite(z[i]) or abs(z[i]) < thr:
            i += 1; continue
        side = -1 if z[i] > 0 else 1          # +1＝買 BNO 沽 USO
        e = i + 1; j = e
        while j < n - 1 and (j - e) < 20 and z[j] * z[i] > 0:
            j += 1
        x = min(j + 1, n - 1) if (j - e) < 20 else j   # 見到 z 過 0 → 翌日收市出；滿 20 日 → 當日收市出
        out.append((idx[e], side * ((b[x] / b[e] - 1) - (u[x] / u[e] - 1)) - COST)); i = x
    return pd.Series(dict(out))


def ts(x):
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 8 and x.std() > 0 else float("nan")


def main():
    pc = lambda v: f"{100 * v:+.2f}%"  # noqa: E731
    d = data(); X = trades(d, 2.0); a, b = X[X.index < SPLIT], X[X.index >= SPLIT]; l3, l12 = X[X.index >= "2023-11-01"], X[X.index >= "2025-11-01"]
    X15, X25 = trades(d, 1.5), trades(d, 2.5); Xx = X[(X.index < "2020-03-01") | (X.index > "2020-05-31")]
    c1 = X.mean() > 0 and ts(X) >= 2.5 and len(X) >= 40; c2 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.8 * a.mean(); c3 = l3.sum() > 0 and l12.sum() > 0
    c4 = X15.mean() > 0 and X25.mean() > 0; c5 = Xx.mean() > 0; ok = c1 and c2 and c3 and c4 and c5
    out = ["# #11033：假設 R34 布蘭特同 WTI 油價差偏離之後回歸（BNO、USO）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；Yahoo 日線；z＝ln(BNO÷USO) 對之前 60 日；|z| ≥ 2 翌日收市反向入，z 過 0 或滿 20 日出；扣來回 0.20%；{START[:7]}–{END[:7]}；只讀研究，只測一次", "",
           "| 組 | 注數 | 每注淨 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("**全期（門檻 2）**", X), ("前半（–2018）", a), ("後半（2019 起）", b), ("最近 3 年", l3), ("最近 12 個月", l12), ("門檻 1.5", X15), ("門檻 2.5", X25), ("剔走 2020 年 3–5 月", Xx)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean()) if len(x) else '—'} | {ts(x):+.2f} | {100 * (x > 0).mean() if len(x) else 0:.0f}% | {pc(x.sum())} |")
    out += ["", f"- (1) 淨 > 0、t ≥ 2.5、≥ 40 注：{'✓' if c1 else '✗'}；(2) 前後半：{'✓' if c2 else '✗'}；(3) 最近 3 年／12 個月：{'✓' if c3 else '✗'}；(4) 鄰近門檻：{'✓' if c4 else '✗'}；(5) 剔走 2020 春：{'✓' if c5 else '✗'}",
            "- 按年淨合計：" + "、".join(f"{y} {pc(g.sum())}（{len(g)}）" for y, g in X.groupby(X.index.year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
