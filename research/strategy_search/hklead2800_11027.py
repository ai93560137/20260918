"""[IDEAS #11027] 假設 R28：恒指期貨帶頭、盈富跟——期貨對盈富偏離大時順期貨方向做盈富 15 分鐘。
規格同門檻以 IDEAS 預先登記為準（11-17 04:25 UTC），只測一次。
用法：HSIMAIN_DIR=<期貨快取> HK_K1M_DIR=<盈富快取> python3 research/strategy_search/hklead2800_11027.py → HKLEAD2800_11027.md"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkbasis_11026 as HB  # noqa: E402
import hkclose_1727 as K    # noqa: E402

OUT = os.path.join(HERE, "HKLEAD2800_11027.md")
COST, COST2 = 0.0003, 0.0010
SPLIT = "2022-11-01"


def etf_prices():
    parts = []
    for y in range(2018, 2027):
        parts.append(pd.read_csv(os.path.join(HB.HL.HX.CACHE, f"2800_{y}.csv"), usecols=["time_hkt", "close"], parse_dates=["time_hkt"]))
    d = pd.concat(parts); d = d[d.close > 0]
    return d.drop_duplicates("time_hkt").set_index("time_hkt").close.sort_index()


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    F = K.load(); S = etf_prices()
    J = pd.concat([F.rename("f"), S.rename("s")], axis=1).dropna(); J = J[(J.index >= K.START) & (J.index <= K.END + " 23:59")]
    J["b"] = np.log(J.f / J.s)   # 11-17 修正：期貨（點數）同盈富（股價）相差約一千倍，要用對數比率，偏離先係百分比單位；第一次跑用 f/s−1 令偏離放大一千倍、幾乎全部畀過濾走
    J["d_"] = J.index.normalize(); J["hm"] = J.index.strftime("%H:%M"); J = J[(J.hm >= "09:31") & (J.hm <= "16:00")]
    J["dev"] = J.b - J.groupby("d_").b.transform(lambda v: v.expanding().median())
    rows = []
    for day, g in J.groupby("d_"):
        g = g.set_index("hm")
        for s in HB.SLOTS:
            h, m = int(s[:2]), int(s[3:]); e = f"{(h * 60 + m + 15) // 60:02d}:{(m + 15) % 60:02d}"
            if s in g.index and e in g.index:
                rows.append((day, s, g.dev[s], g.s[e] / g.s[s] - 1))
    G = pd.DataFrame(rows, columns=["d", "slot", "dev", "y"]); G = G[(G.dev.abs() < 0.01) & (G.y.abs() < 0.03)]
    b, t = HB.clustered_t(G.y.values, G.dev.values, G.d.values)
    A, B = G[G.d < SPLIT], G[G.d >= SPLIT]
    bA, tA = HB.clustered_t(A.y.values, A.dev.values, A.d.values); bB, tB = HB.clustered_t(B.y.values, B.dev.values, B.d.values)
    G = G.sort_values(["slot", "d"]); G["thr"] = G.groupby("slot").dev.transform(lambda v: v.abs().rolling(250, min_periods=250).quantile(0.9).shift(1))
    T = G[G.thr.notna() & (G.dev.abs() > G.thr)].sort_values("d")
    gross = pd.Series((np.sign(T.dev) * T.y).values, index=T.d.values); net = gross - COST; daily = net.groupby(level=0).sum()
    tnet = float(daily.mean() / daily.std(ddof=1) * np.sqrt(len(daily)))
    a, bb = net[net.index < SPLIT], net[net.index >= SPLIT]; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    c1 = b > 0 and t >= 3.0 and bA > 0 and bB > 0
    c2 = net.mean() > 0 and tnet >= 2.5 and a.mean() > 0 and bb.mean() > 0 and l3.sum() > 0 and l12.sum() > 0
    out = ["# #11027：假設 R28 恒指期貨帶頭、盈富跟（15 分鐘）", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HK.HSImain 同 HK.02800 1 分鐘 K；{G.d.nunique()} 日、{len(G)} 格；單位：點子；只讀研究；#11026 已睇過指數版本；第一次跑有單位錯誤（見程式註解），修正後重跑，門檻冇改", "",
           "| 統計關：盈富之後 15 分鐘回報對 d | 斜率 | t |", "|---|---|---|",
           f"| 全期 | {b:+.3f} | {t:+.2f} |", f"| 前半 | {bA:+.3f} | {tA:+.2f} |", f"| 後半 | {bB:+.3f} | {tB:+.2f} |", "",
           f"- d 標準差 {bp(G.dev.std())} 點子（盈富最細價位約 2–4 點子，買賣跳動會令 d 好嘈）", "",
           "| 交易關（扣 0.03%） | 筆數 | 每筆淨 | 為正 | 合計 |", "|---|---|---|---|---|"]
    for lab, x in (("全期", net), ("前半", a), ("後半", bb), ("最近 3 年", l3), ("最近 12 個月", l12)):
        out.append(f"| {lab} | {len(x)} | {bp(x.mean())} | {100 * (x > 0).mean():.0f}% | {bp(x.sum())} |")
    out += ["", f"- 未扣成本每筆 {bp(gross.mean())}；扣 0.03% 每日 t {tnet:+.2f}；扣 0.10%（富途實際）每筆 {bp((gross - COST2).mean())}",
            f"- 統計關：{'✓' if c1 else '✗'}；交易關：{'✓' if c2 else '✗'}", "",
            f"## 判決：**{'✅ 合格' if (c1 and c2) else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
