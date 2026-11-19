"""[IDEAS #11026] 假設 R27：恒指期貨對現貨嘅日內基差偏離 → 之後 15 分鐘期貨回歸。
規格同門檻以 IDEAS 預先登記為準（11-17 03:25 UTC），只測一次。
用法：HSIMAIN_DIR=<期貨快取> HK_K1M_DIR=<指數快取> python3 research/strategy_search/hkbasis_11026.py → HKBASIS_11026.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkclose_1727 as K     # noqa: E402  期貨
import hkleadfx_11002 as HL  # noqa: E402  指數 1 分鐘

OUT = os.path.join(HERE, "HKBASIS_11026.md")
COST = 0.00015
SPLIT = "2022-11-01"
SLOTS = ["09:45", "10:00", "10:15", "10:30", "10:45", "11:00", "11:15", "11:30", "11:45",
         "13:15", "13:30", "13:45", "14:00", "14:15", "14:30", "14:45", "15:00", "15:15", "15:30"]


def idx_prices():
    parts = []
    for y in range(2018, 2027):
        parts.append(pd.read_csv(os.path.join(HL.HX.CACHE, f"HSI_{y}.csv"), usecols=["time_hkt", "close"], parse_dates=["time_hkt"]))
    d = pd.concat(parts); d = d[d.close > 0]
    return d.drop_duplicates("time_hkt").set_index("time_hkt").close.sort_index()


def clustered_t(y, x, g):
    """單變數 OLS 斜率，按日聚類標準誤。"""
    X = np.column_stack([np.ones(len(x)), x]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    Xe = X * e[:, None]; S = pd.DataFrame(Xe).groupby(np.asarray(g)).sum().values; meat = S.T @ S
    iX = np.linalg.inv(X.T @ X); V = iX @ meat @ iX
    return float(b[1]), float(b[1] / np.sqrt(V[1, 1]))


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    F = K.load(); S = idx_prices()
    J = pd.concat([F.rename("f"), S.rename("s")], axis=1).dropna()
    J = J[(J.index >= K.START) & (J.index <= K.END + " 23:59")]
    J["b"] = J.f / J.s - 1; J["d_"] = J.index.normalize(); J["hm"] = J.index.strftime("%H:%M")
    J = J[(J.hm >= "09:31") & (J.hm <= "16:00")]
    J["med"] = J.groupby("d_").b.transform(lambda v: v.expanding().median())
    J["dev"] = J.b - J.med
    rows = []
    for day, g in J.groupby("d_"):
        g = g.set_index("hm")
        for s in SLOTS:
            h, m = int(s[:2]), int(s[3:]); e = f"{(h * 60 + m + 15) // 60:02d}:{(m + 15) % 60:02d}"
            if s in g.index and e in g.index:
                rows.append((day, s, g.dev[s], g.f[e] / g.f[s] - 1, g.s[e] / g.s[s] - 1))
    G = pd.DataFrame(rows, columns=["d", "slot", "dev", "yf", "ys"])
    G = G[(G.dev.abs() < 0.01) & (G.yf.abs() < 0.03)]
    b, t = clustered_t(G.yf.values, G.dev.values, G.d.values)
    A, B = G[G.d < SPLIT], G[G.d >= SPLIT]
    bA, tA = clustered_t(A.yf.values, A.dev.values, A.d.values); bB, tB = clustered_t(B.yf.values, B.dev.values, B.d.values)
    bs, tsx = clustered_t(G.ys.values, G.dev.values, G.d.values)
    G = G.sort_values(["slot", "d"]); G["thr"] = G.groupby("slot").dev.transform(lambda v: v.abs().rolling(250, min_periods=250).quantile(0.9).shift(1))
    T = G[G.thr.notna() & (G.dev.abs() > G.thr)].sort_values("d")
    net = pd.Series((-np.sign(T.dev) * T.yf - COST).values, index=T.d.values); daily = net.groupby(level=0).sum()
    a, bb = net[net.index < SPLIT], net[net.index >= SPLIT]; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    tnet = float(daily.mean() / daily.std(ddof=1) * np.sqrt(len(daily))) if len(daily) > 5 else float("nan")
    c1 = b < 0 and t <= -3.0 and bA < 0 and bB < 0
    c2 = net.mean() > 0 and tnet >= 2.5 and a.mean() > 0 and bb.mean() > 0 and bb.mean() >= 0.8 * a.mean() and l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2
    gross = net + COST
    out = ["# #11026：假設 R27 恒指期貨日內基差偏離 → 之後 15 分鐘期貨回歸", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HK.HSImain 同 HK.800000 1 分鐘 K；{K.START[:7]}–{K.END[:7]}；{G.d.nunique()} 日、{len(G)} 格；d＝基差減當日到嗰刻為止嘅中位數；單位：點子；只讀研究，只測一次", "",
           "## 統計關：期貨之後 15 分鐘回報對 d 迴歸（按日聚類）", "", "| 段 | 斜率 | t |", "|---|---|---|",
           f"| 全期 | {b:+.3f} | {t:+.2f} |", f"| 前半（–2022-10） | {bA:+.3f} | {tA:+.2f} |", f"| 後半（2022-11 起） | {bB:+.3f} | {tB:+.2f} |",
           f"| 只報：指數同窗回報對 d | {bs:+.3f} | {tsx:+.2f} |", "",
           f"- d 嘅標準差 {bp(G.dev.std())} 點子；斜率 {b:+.3f} 即係 d 每偏 1 點子，期貨之後 15 分鐘平均走 {b:+.3f} 點子", "",
           "## 交易關：|d| > 滾動第 90 百分位，反方向做期貨 15 分鐘，扣 1.5 點子", "",
           "| 段 | 筆數 | 每筆淨 | 為正 | 合計 |", "|---|---|---|---|---|"]
    for lab, x in (("全期", net), ("前半", a), ("後半", bb), ("最近 3 年", l3), ("最近 12 個月", l12)):
        out.append(f"| {lab} | {len(x)} | {bp(x.mean())} | {100 * (x > 0).mean():.0f}% | {bp(x.sum())} |")
    out += ["", f"- 未扣成本每筆 {bp(gross.mean())}；每日淨合計 t {tnet:+.2f}（{len(daily)} 日有單）",
            f"- 統計關：{'✓' if c1 else '✗'}；交易關：{'✓' if c2 else '✗'}",
            "- 按年每筆淨：" + "、".join(f"{y} {bp(g.mean())}（{len(g)}）" for y, g in net.groupby(pd.DatetimeIndex(net.index).year)), "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
