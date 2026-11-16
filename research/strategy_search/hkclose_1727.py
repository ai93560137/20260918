"""[IDEAS #1727] 假設 H140：港股收市競價漂移——恒指期貨 15:55 買、16:10 賣（半日市 11:55→12:10）。
規格同門檻以 IDEAS #1727 預先登記為準（11-16 09:45 UTC，天覆陣登記；🔭 研究助手照原規格一次過跑，冇改門檻同窗口）。
用法：HSIMAIN_DIR=<快取> python3 research/strategy_search/hkclose_1727.py → HKCLOSE_1727.md
數據：富途 HK.HSImain 1 分鐘 K（GCS futu/research/k1m/HSImain/<年>.csv 或 <年>.csv.partNNN，只有第一段有表頭，按次序接；time_hkt＝K 線結束分鐘；冇轉倉調整）。CSV 唔入 repo。"""
import datetime as dt
import glob
import io
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "HKCLOSE_1727.md")
CACHE = os.environ.get("HSIMAIN_DIR", "/tmp/hsimain")
COST = 0.00015          # 來回 1.5 點子
START, END, SPLIT = "2018-11-01", "2026-10-31", "2022-11-01"
COLS = ["code", "time_hkt", "open", "high", "low", "close", "volume", "turnover"]


def fetch():
    os.makedirs(CACHE, exist_ok=True)
    ls = subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "scripts", "gcp_agent.py"), "bucket", "--prefix", "futu/research/k1m/HSImain/"], capture_output=True, text=True).stdout
    for obj in re.findall(r"(futu/research/k1m/HSImain/\S+)", ls):
        fn = os.path.join(CACHE, os.path.basename(obj))
        if not os.path.exists(fn):
            open(fn, "wb").write(subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "scripts", "gcp_agent.py"), "cat", "--object", obj, "--bytes", "99999999"], capture_output=True).stdout)


def load():
    fetch(); frames = []
    for y in range(2018, 2027):
        parts = sorted(glob.glob(os.path.join(CACHE, f"{y}.csv.part*")), key=lambda p: int(p.rsplit("part", 1)[1])) or glob.glob(os.path.join(CACHE, f"{y}.csv"))
        txt = "".join(open(p).read() for p in parts)
        lines = [ln for ln in txt.splitlines() if ln.strip() and not ln.startswith("code,")]
        frames.append(pd.read_csv(io.StringIO("\n".join(lines)), names=COLS, parse_dates=["time_hkt"]))
    d = pd.concat(frames).drop_duplicates("time_hkt").sort_values("time_hkt")
    return d[(d.time_hkt >= START) & (d.time_hkt <= END + " 23:59")].set_index("time_hkt").close


def ts(x):
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 5 and x.std() > 0 else float("nan")


def main():
    bp = lambda v: f"{1e4 * v:+.2f}"  # noqa: E731
    P = load()
    day = P.index.normalize(); hm = P.index.strftime("%H:%M")
    W = pd.DataFrame({"d": day, "hm": hm, "c": P.values})
    W = W[W.hm.isin(["11:55", "12:00", "12:10", "15:55", "16:00", "16:10", "16:30"])].pivot_table(index="d", columns="hm", values="c", aggfunc="last")
    full = W["15:55"].notna() & W["16:10"].notna()
    half = ~full & W["11:55"].notna() & W["12:10"].notna() & W["16:00"].isna()
    r = pd.concat([(W["16:10"] / W["15:55"] - 1)[full], (W["12:10"] / W["11:55"] - 1)[half]]).sort_index()
    r = r[r.abs() < 0.03]
    a, b = r[r.index < SPLIT], r[r.index >= SPLIT]
    net = r - COST; l3, l12 = net[net.index >= "2023-11-01"], net[net.index >= "2025-11-01"]
    sh = net.mean() / net.std(ddof=1) * np.sqrt(252)
    c1 = r.mean() > 0 and ts(r) >= 3.5
    c2 = a.mean() > 0 and b.mean() > 0 and b.mean() >= 0.75 * a.mean()
    c3 = net.mean() > 0 and ts(net) >= 3.0 and l3.sum() > 0 and l12.sum() > 0 and sh >= 1.0
    ok = c1 and c2 and c3
    seg = {"15:55→16:00": W["16:00"] / W["15:55"] - 1, "16:00→16:10": W["16:10"] / W["16:00"] - 1, "16:10→16:30": W["16:30"] / W["16:10"] - 1}
    out = ["# #1727：假設 H140 港股收市競價漂移——恒指期貨 15:55 買、16:10 賣", "",
           f"- 更新 {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC；富途 HK.HSImain 1 分鐘 K（K 線結束分鐘；主力連續，冇轉倉調整，同日內計唔受影響）；{START[:7]}–{END[:7]}；全日市 {int(full.sum())} 日、半日市 {int(half.sum())} 日；單位：點子（基點）；只讀研究，照 #1727 原規格只跑一次（🔭 研究助手代跑）", "",
           "| 段 | 日數 | 平均 | t | 為正 |", "|---|---|---|---|---|"]
    for lab, x in (("全期（未扣成本）", r), ("前半（–2022-10）", a), ("後半（2022-11 起）", b), ("扣 1.5 點子：全期", net), ("扣成本：最近 3 年", l3), ("扣成本：最近 12 個月", l12)):
        out.append(f"| {lab} | {len(x)} | {bp(x.mean())} | {ts(x):+.2f} | {100 * (x > 0).mean():.0f}% |")
    out += ["", f"- 扣成本：最近 3 年合計 {bp(l3.sum())}、最近 12 個月合計 {bp(l12.sum())}；年化 Sharpe {sh:+.2f}",
            f"- (1) 全期平均 > 0、t ≥ 3.5：{'✓' if c1 else '✗'}；(2) 前後半都正、後半 ≥ 前半 75%：{'✓' if c2 else '✗'}（後半÷前半 {b.mean() / a.mean() if a.mean() else float('nan'):.2f}）；(3) 扣成本 t ≥ 3、最近 3 年／12 個月正、Sharpe ≥ 1：{'✓' if c3 else '✗'}",
            "- 按年（未扣成本）：" + "、".join(f"{y} {bp(g.mean())}（{len(g)}）" for y, g in r.groupby(r.index.year)), "",
            "## 分段（只報，全日市）", "", "| 段 | 平均 | t | 日數 |", "|---|---|---|---|"]
    for k, x in seg.items():
        x = x[full].dropna(); x = x[x.abs() < 0.03]
        out.append(f"| {k} | {bp(x.mean())} | {ts(x):+.2f} | {len(x)} |")
    out += ["", "- 恒指（現貨）最後一根 16:00 K 已包收市競價：富途數據 VM 用 2025 年 246 日核實 16:00 close＝官方收市價（11-16 報）", "",
            f"## 判決：**{'✅ 合格' if ok else '❌ 唔合格'}**", ""]
    open(OUT, "w").write("\n".join(out) + "\n"); print("\n".join(out))


if __name__ == "__main__":
    main()
