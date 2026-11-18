"""🔵 TACO 通道（SPX 現貨日線）——使用者 10-24／11-17 SPX 篇。

下緣：2025/4/7 低點 4,835.04 連 2026/3/30 低點 6,316.91（Yahoo ^GSPC 日線；使用者寫 3/31，4 小時圖低點落喺 3/30 美東時段），
再按使用者 11/17「通道下緣 7,289」對正（Yahoo 算出 7,280，差 9 點）。
上緣：平行，穿過 2025/10/29 高點 6,920.34（4/7 之後離下緣最遠嘅高點，寬度 1,225 點，同使用者圖量出嚟一致）。中線＝下緣＋612.5。

用法：python3 research/longfei_analyst/mimic/taco_channel.py --src <VCP 分支抽出目錄> --out <png> [--since 2025-03-01]
<src> 要有 data/equities/us/_GSPC/prices_2025.csv、prices_2026.csv（breadth_weekly.py 嘅 extract 會抽）。
"""
from __future__ import annotations

import argparse
import csv
import datetime as D
import os
from pathlib import Path

A_DATE, A_LOW = "2025-04-07", 4835.04
B_DATE, B_LOW = "2026-03-30", 6316.9102
ANCHOR_DATE, ANCHOR = "2026-11-17", 7289.0      # 使用者 11/17 數字
WIDTH = 1225.0                                   # 上緣穿 2025/10/29 高 6,920.34
GAP = (7314, 7370, "2026-07-30", "7/30 缺口 7,314-7,370")
SLOPE = (B_LOW - A_LOW) / (D.date.fromisoformat(B_DATE).toordinal() - D.date.fromisoformat(A_DATE).toordinal())


def lower(day: str) -> float:
    return ANCHOR + SLOPE * (D.date.fromisoformat(day).toordinal() - D.date.fromisoformat(ANCHOR_DATE).toordinal())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--since", default="2025-03-01")
    ap.add_argument("--ahead", type=int, default=60, help="右邊延伸幾多個交易日")
    a = ap.parse_args()
    rows = []
    for y in (2025, 2026):
        p = Path(a.src) / f"data/equities/us/_GSPC/prices_{y}.csv"
        if p.exists():
            rows += [(r["Date"], float(r["Open"]), float(r["High"]), float(r["Low"]), float(r["Close"]))
                     for r in csv.DictReader(open(p)) if r.get("Close")]
    closes = [r[4] for r in rows]
    sma = {n: [sum(closes[max(0, i - n + 1):i + 1]) / n if i >= n - 1 else None for i in range(len(rows))] for n in (50, 100, 200)}
    keep = [i for i, r in enumerate(rows) if r[0] >= a.since]

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for f in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"):
        if os.path.exists(f):
            font_manager.fontManager.addfont(f)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
            break
    fig, ax = plt.subplots(figsize=(16, 8.8), dpi=125)
    fig.patch.set_facecolor("#131722"); ax.set_facecolor("#131722")
    xs = list(range(len(keep)))
    for x, i in zip(xs, keep):
        _, o, h, l, c = rows[i]
        col = "#26a69a" if c >= o else "#ef5350"
        ax.vlines(x, l, h, color=col, lw=0.8)
        ax.vlines(x, min(o, c), max(o, c), color=col, lw=2.6)
    for n, col in ((50, "#ff9800"), (100, "#4caf50"), (200, "#e53935")):
        ax.plot(xs, [sma[n][i] for i in keep], color=col, lw=1.2, label=f"SMA {n}  {sma[n][-1]:,.2f}")
    # 交易日 → 日曆日：已知部分用真日期，右邊延伸按 7/5 推
    days = [rows[i][0] for i in keep]
    last = D.date.fromisoformat(days[-1])
    ext = [(last + D.timedelta(days=round(k * 7 / 5))).isoformat() for k in range(1, a.ahead + 1)]
    allx = list(range(len(days) + len(ext))); alld = days + ext
    lo = [lower(d) for d in alld]
    ax.plot(allx, lo, color="#2962ff", lw=2, label="TACO 通道下緣")
    ax.plot(allx, [v + WIDTH for v in lo], color="#2962ff", lw=2, label="TACO 通道上緣")
    ax.plot(allx, [v + WIDTH / 2 for v in lo], color="#d1d4dc", lw=1.4, ls="--", label="通道中線")
    g0 = days.index(next(d for d in days if d >= GAP[2]))
    ax.add_patch(plt.Rectangle((g0, GAP[0]), len(days) + 25 - g0, GAP[1] - GAP[0], facecolor="#d1d4dc", alpha=0.18,
                               edgecolor="#ffffff", lw=1))
    ax.text(g0 + 3, (GAP[0] + GAP[1]) / 2, GAP[3], color="#ffeb3b", fontsize=12, va="center", style="italic")
    for d, txt, y in ((A_DATE, "2025/4/7 低點", A_LOW), (B_DATE, "2026/3/30-31 低點", B_LOW)):
        if d in days:
            x = days.index(d)
            ax.annotate(txt, (x, y), (x, y - 260), color="#ffffff", ha="center", fontsize=11,
                        arrowprops=dict(arrowstyle="-|>", color="#ffeb3b", lw=2))
    xl = len(days) - 1
    ax.text(len(allx) - 2, lo[-1] - 420, f"TACO 通道（2025/4/7－2026/3/31 低點）\n11/17 下緣 {ANCHOR:,.0f}　中線 {ANCHOR + WIDTH / 2:,.0f}　上緣 {ANCHOR + WIDTH:,.0f}",
            color="#ffffff", fontsize=12, ha="right", va="top", style="italic")
    lo_all = min(rows[i][3] for i in keep); hi_all = max(rows[i][2] for i in keep)
    ax.set_ylim(lo_all - 300, max(hi_all, lower(alld[-1]) + WIDTH / 2) + 250)
    ax.set_xlim(-2, len(allx) + 2)
    ticks = [i for i, d in enumerate(alld) if i == 0 or d[:7] != alld[i - 1][:7]]
    ticks = ticks[::2] if len(ticks) > 16 else ticks
    ax.set_xticks(ticks); ax.set_xticklabels([alld[i][:7] for i in ticks], color="#d1d4dc", fontsize=9)
    ax.yaxis.tick_right(); ax.tick_params(colors="#d1d4dc")
    for s in ax.spines.values():
        s.set_color("#2a2e39")
    ax.grid(color="#2a2e39", lw=0.5)
    r = rows[-1]
    ax.set_title(f"S&P 500 Index（SPX）· 1D   O{r[1]:,.2f} H{r[2]:,.2f} L{r[3]:,.2f} C{r[4]:,.2f}  ({r[0]})",
                 color="#d1d4dc", loc="left", fontsize=12)
    ax.legend(loc="upper left", facecolor="#131722", labelcolor="#d1d4dc", fontsize=10)
    fig.text(0.01, 0.985, "分析專欄模仿使用者畫法：下緣按使用者 11/17 數字 7,289 對正；上緣平行穿 2025/10/29 高點", color="#787b86", fontsize=9, va="top")
    fig.tight_layout(rect=(0, 0, 1, 0.975))
    fig.savefig(a.out, facecolor=fig.get_facecolor())
    print(a.out, "11/17 下緣", ANCHOR, "斜率/日曆日", round(SLOPE, 3), "最新", r[0], r[4], "當日下緣", round(lower(r[0]), 1))


if __name__ == "__main__":
    main()
