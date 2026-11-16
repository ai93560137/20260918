"""[IDEAS #11000] 假設 R1：恒指期指結算日（每月倒數第二個交易日）嘅價格壓力 → 翌日反轉。
規格同門檻以 IDEAS 預先登記為準（11-16 UTC），只測一次。
用法：HK_K1M_DIR=<快取> python3 research/strategy_search/hkexpiry_11000.py → HKEXPIRY_11000.md
數據：富途 1 分鐘 K（GCS futu/research/k1m/{HSI,2800}/<年>.csv；快取檔名 <code>_<年>.csv，唔入 repo）。"""
import datetime as dt
import os
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "HKEXPIRY_11000.md")
CACHE = os.environ.get("HK_K1M_DIR", "/tmp/hk_k1m")
COST = 0.0010          # 盈富來回成本（預先登記）
SPLIT = "2022-11-01"   # 前半 / 後半
START, END = "2018-11-12", "2026-10-31"
TIMES = ["09:30", "12:00", "13:01", "16:00"]  # 下午第一根 K 係 13:01


def load(code):
    os.makedirs(CACHE, exist_ok=True); parts = []
    for y in range(2018, 2027):
        fn = os.path.join(CACHE, f"{code}_{y}.csv")
        if not os.path.exists(fn) or os.path.getsize(fn) < 1000:
            open(fn, "wb").write(subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "scripts", "gcp_agent.py"), "cat", "--object",
                                                 f"futu/research/k1m/{code}/{y}.csv", "--bytes", "99999999"], capture_output=True).stdout)
        parts.append(pd.read_csv(fn, usecols=["time_hkt", "close"], parse_dates=["time_hkt"]))
    d = pd.concat(parts); d = d[d.close > 0]; d["d"] = d.time_hkt.dt.normalize(); d["hm"] = d.time_hkt.dt.strftime("%H:%M")
    w = d[d.hm.isin(TIMES)].pivot_table(index="d", columns="hm", values="close", aggfunc="last")
    w = w[(w.index >= START) & (w.index <= END)]
    w["close"] = w["16:00"].fillna(w["12:00"])  # 半日市 12:00 收
    return w.dropna(subset=["09:30", "close"])


def ts(x):
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def ols(y, x):
    """斜率同 t（普通 OLS 標準誤）。"""
    m = pd.concat([y, x], axis=1).dropna(); yy, xx = m.iloc[:, 0].values, m.iloc[:, 1].values
    X = np.column_stack([np.ones(len(xx)), xx]); b, *_ = np.linalg.lstsq(X, yy, rcond=None)
    e = yy - X @ b; s2 = e @ e / (len(yy) - 2); V = s2 * np.linalg.inv(X.T @ X)
    return float(b[1]), float(np.sqrt(V[1, 1])), len(yy)


def expiry_days(idx):
    s = pd.Series(idx, index=idx); g = s.groupby([idx.year, idx.month])
    return pd.DatetimeIndex([v.iloc[-2] for _, v in g if len(v) >= 2])


def main():
    pc = lambda v: f"{100 * v:+.3f}%"  # noqa: E731
    H, E = load("HSI"), load("2800")
    days = H.index
    exp = expiry_days(days)
    exp = exp[exp < days[-1]]  # 要有翌日
    # 最後一個月未完：月尾未到嘅月份唔算（2026-10 有完整數據）
    rE = H.close / H["09:30"] - 1
    rN = H.close.shift(-1) / H.close - 1
    isE = days.isin(exp)
    bE, seE, nE = ols(rN[isE], rE[isE])
    bC, seC, nC = ols(rN[~isE], rE[~isE])
    tE = bE / seE; tdiff = (bE - bC) / np.sqrt(seE ** 2 + seC ** 2)
    # 交易版（盈富真實價）
    Er = E.reindex(days)
    sig = -np.sign(rE[isE])
    gross = sig * (Er.close.shift(-1) / Er.close - 1)[isE]
    net = (gross - COST).dropna()
    a, b = net[net.index < SPLIT], net[net.index >= SPLIT]
    l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    c1, c2 = bE < 0 and tE <= -2.5, tdiff <= -2.0
    c3 = net.mean() > 0 and ts(net) >= 2.0 and a.mean() > 0 and b.mean() > 0 and l3.sum() > 0 and l12.sum() > 0
    ok = c1 and c2 and c3
    am = (H["12:00"] / H["09:30"] - 1); pm = (H.close / H["13:01"] - 1)
    out = ["# #11000：假設 R1 恒指期指結算日價格壓力 → 翌日反轉", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；恒指同盈富 1 分鐘 K（富途）；{START}–{END}；結算日（每月倒數第二個交易日）{int(isE.sum())} 個、其他日 {int((~isE).sum())} 個；只讀研究，只測一次",
           "- 結算日由數據入面每月交易日推算（颱風／黑雨停市日可能令個別月份錯一日，影響好細）", "",
           "## 主檢驗：翌日回報 r_N 對結算日日內回報 r_E 迴歸（恒指）", "",
           "| 組 | 斜率 | t | 日數 |", "|---|---|---|---|",
           f"| 結算日 | {bE:+.3f} | {tE:+.2f} | {nE} |", f"| 其他日（對照） | {bC:+.3f} | {bC / seC:+.2f} | {nC} |",
           f"| 差（結算日 − 對照） | {bE - bC:+.3f} | {tdiff:+.2f} | |", "",
           f"- (1) 結算日斜率 < 0 且 t ≤ −2.5：{'✓' if c1 else '✗'}；(2) 差 t ≤ −2.0：{'✓' if c2 else '✗'}", "",
           "## 交易版（盈富真實價，結算日 16:00 逆日內方向，翌日 16:00 平，扣來回 0.10%）", "",
           "| 段 | 次數 | 每次淨平均 | t | 為正 | 合計 |", "|---|---|---|---|---|---|"]
    for lab, x in (("全期", net), (f"前半（–{SPLIT[:7]}）", a), ("後半", b), ("最近 3 年", l3), ("最近 12 個月", l12)):
        out.append(f"| {lab} | {len(x)} | {pc(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% | {pc(x.sum())} |")
    out += ["", f"- 未扣成本每次平均 {pc(gross.mean())}（t {ts(gross):+.2f}）；(3) 交易版門檻：{'✓' if c3 else '✗'}",
            "- 按年淨合計：" + "、".join(f"{y} {pc(g.sum())}（{len(g)}）" for y, g in net.groupby(net.index.year)), "",
            "## 副報（唔計判決）：恒指上下午", "",
            f"- 結算日 09:30→12:00 平均 {pc(am[isE].mean())}（t {ts(am[isE]):+.2f}），其他日 {pc(am[~isE].mean())}",
            f"- 結算日 13:01→收市 平均 {pc(pm[isE].mean())}（t {ts(pm[isE]):+.2f}），其他日 {pc(pm[~isE].mean())}",
            f"- 結算日日內 r_E 平均 {pc(rE[isE].mean())}（t {ts(rE[isE]):+.2f}）；翌日 r_N 平均 {pc(rN[isE].mean())}（t {ts(rN[isE]):+.2f}）", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
