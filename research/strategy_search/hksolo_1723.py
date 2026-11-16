"""[IDEAS #1723] 假設 H136：港股「獨市時段」——A 股午休（11:30–12:00）同 A 股收市後（15:00–16:00）恒指有冇偏強。規格同門檻以 IDEAS 預先登記為準（11-15 UTC）。
數據：GCS futu/research/k1m/{HSI,2800}/<年>.csv（富途 1 分鐘 K，time_hkt＝K 線結束分鐘）；本機快取 HK_K1M_DIR（預設 /tmp/hk_k1m），冇就用 gcp_agent.py cat 下載。
用法：python3 research/strategy_search/hksolo_1723.py → HKSOLO_1723.md"""
import datetime as dt
import os
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hkreopen_1658 as HR   # noqa: E402

OUT = os.path.join(HERE, "HKSOLO_1723.md"); CACHE = os.environ.get("HK_K1M_DIR", "/tmp/hk_k1m"); COST = 0.0003; SPLIT = "2022-11-01"
TIMES = ["09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "13:30", "14:00", "14:30", "15:00", "15:30", "15:55", "16:00"]


def load(code):
    os.makedirs(CACHE, exist_ok=True); parts = []
    for y in range(2018, 2027):
        fn = os.path.join(CACHE, f"{code}_{y}.csv")
        if not os.path.exists(fn) or os.path.getsize(fn) < 1000:
            open(fn, "wb").write(subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "scripts", "gcp_agent.py"), "cat", "--object", f"futu/research/k1m/{code}/{y}.csv", "--bytes", "99999999"], capture_output=True).stdout)
        parts.append(pd.read_csv(fn, usecols=["time_hkt", "close"], parse_dates=["time_hkt"]))
    d = pd.concat(parts); d = d[d.close > 0]; d["d"] = d.time_hkt.dt.normalize(); d["hm"] = d.time_hkt.dt.strftime("%H:%M")
    return d[d.hm.isin(TIMES)].pivot_table(index="d", columns="hm", values="close", aggfunc="last")


def ts(x):
    x = x.dropna(); return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 20 and x.std() > 0 else float("nan")


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    H, E = load("HSI"), load("2800"); H = H[(H.index >= "2018-11-12") & (H.index <= "2026-10-31")]; E = E.reindex(H.index)
    sh = HR.yahoo_ohlcv("000001.SS"); H = H[H.index <= sh.index.max()]; E = E.reindex(H.index)   # [11-16 更正] 上證數據最後一日之後唔判休市
    cn_open = H.index.isin(sh.index); N, X = H[cn_open], H[~cn_open]
    N15, E15 = N["15:55"], E["15:55"]
    W = {"main": ("11:30", "12:00"), "sub": ("15:00", "16:00"), "c_main": ("11:00", "11:30"), "c_sub": ("14:00", "15:00")}
    R = pd.DataFrame({k: N[b] / N[a] - 1 for k, (a, b) in W.items()}); RE = pd.DataFrame({k: E[b] / E[a] - 1 for k, (a, b) in W.items()}).reindex(R.index)
    PT = [x for x in TIMES[1:] if x != "15:55"]
    out = ["# #1723：假設 H136 港股「獨市時段」（A 股午休 11:30–12:00、A 股收市後 15:00–16:00）", "", f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；恒指同盈富 1 分鐘 K（富途）；2018-11-12–2026-10-31；兩地都開市 {len(N)} 日、內地休市而香港開市 {len(X)} 日；單位：點子；只讀研究", "",
           "| 窗（恒指） | 全期（t，日數） | 前半 | 後半 | 對照窗 | 減對照（t） | 盈富扣成本：最近 3 年合計／最近 12 個月合計 | 判決 |", "|---|---|---|---|---|---|---|---|"]; res = {}
    for k, ck, lab, per in (("main", "c_main", "**11:30→12:00（主）**", 1.0), ("sub", "c_sub", "15:00→16:00（副）", 1.0)):
        x = R[k].dropna(); a, b = x[x.index < SPLIT], x[x.index >= SPLIT]; dif = (R[k] - R[ck] * per).dropna(); net = RE[k].dropna() - COST; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
        ok = x.mean() > 0 and ts(x) >= 3.5 and a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.75 * a.mean() and ts(dif) >= 2.5 and l3.sum() > 0 and l12.sum() > 0; res[k] = ok
        out.append(f"| {lab} | {bp(x.mean())}（{ts(x):+.2f}，{len(x)}） | {bp(a.mean())}（{ts(a):+.2f}） | {bp(b.mean())}（{ts(b):+.2f}） | {bp(R[ck].mean())} | {bp(dif.mean())}（{ts(dif):+.2f}） | {bp(l3.sum())}／{bp(l12.sum())} | {'✅' if ok else '❌'} |")
    dsub = (R["sub"] - R["c_sub"]).dropna(); out += ["", f"- 盈富真實成交價（未扣成本）：主窗 {bp(RE.main.mean())}（t {ts(RE.main):+.2f}）；副窗 {bp(RE['sub'].mean())}（t {ts(RE['sub']):+.2f}）；另 15:00→15:55 恒指 {bp((N15 / N['15:00'] - 1).mean())}、盈富 {bp((E15 / E['15:00'] - 1).reindex(R.index).mean())}（只報：睇升幅係咪集中喺最後五分鐘）",
            "- 按年（主窗／副窗，恒指）：" + "、".join(f"{y} {bp(g.main.mean())}／{bp(g['sub'].mean())}" for y, g in R.groupby(R.index.year)),
            "", "內地休市日（香港獨市全日）日內累計路徑（恒指，由 09:30 起，點子；只報）：", "", "| | " + " | ".join(PT) + " |", "|---|" + "---|" * (len(PT)),
            f"| 內地休市日（{len(X)}） | " + " | ".join(bp((X[tm] / X['09:30'] - 1).mean()) for tm in PT) + " |", f"| 普通日（{len(N)}） | " + " | ".join(bp((N[tm] / N['09:30'] - 1).mean()) for tm in PT) + " |",
            "", f"- 判決：主窗 **{'✅ 合格' if res['main'] else '❌ 唔合格'}**；副窗 **{'✅ 合格' if res['sub'] and ts(dsub) >= 2.5 else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
